"""Run the article examples through an OpenAI-compatible Chat Completions API.

Extraction uses the included prompts. Reasoning tasks use templates you supply.
The runner saves queries, responses and parsed intermediate records to the
Git-ignored output directory by default.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

from parse_model_responses import parse_row
from public_prompt_io import absolute_path, read_reasoning_template, root_path


DEFAULT_URL = "https://maas-api.cn-huabei-1.xf-yun.com/v2/chat/completions"
DEFAULT_MODEL = "spark-x2.6"
BUILDERS = {
    "global_best": "scripts/02_structured_data/global_best/build_queries.py",
    "same_monomer_best": "scripts/02_structured_data/same_monomer_best/build_queries.py",
    "two_node": "scripts/03_training_data/two_node/build_queries.py",
    "multi_node": "scripts/03_training_data/multi_node/build_queries.py",
}
INPUTS = {
    "global_best": "global_best_record.jsonl",
    "same_monomer_best": "paper_input.jsonl",
    "two_node": "global_best_record.jsonl",
    "multi_node": "global_best_record.jsonl",
}
DEFAULT_EXAMPLE = "nat_commun_2024_50839_3"


def read_env_file(path):
    values = {}
    if not path.exists():
        return values
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        if text.startswith("export "):
            text = text[7:]
        name, separator, value = text.partition("=")
        if not separator or not name.strip():
            raise ValueError(f"Invalid environment setting on line {number} of {path}")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[name.strip()] = value
    return values


def configured_root(explicit_root, env_file):
    if explicit_root is not None:
        return root_path(explicit_root)
    if os.environ.get("CKC_EVO_ROOT"):
        return root_path(os.environ["CKC_EVO_ROOT"])
    file_root = read_env_file(env_file).get("CKC_EVO_ROOT")
    return root_path(file_root) if file_root else root_path()


def api_config(path):
    values = read_env_file(path)
    for name in ("CKC_EVO_API_URL", "CKC_EVO_API_BASE_URL", "CKC_EVO_API_MODEL", "CKC_EVO_API_KEY", "CKC_EVO_API_TIMEOUT"):
        if os.environ.get(name):
            values[name] = os.environ[name]
    url = values.get("CKC_EVO_API_URL") or (
        values["CKC_EVO_API_BASE_URL"].rstrip("/") + "/chat/completions"
        if values.get("CKC_EVO_API_BASE_URL") else DEFAULT_URL
    )
    model = values.get("CKC_EVO_API_MODEL") or DEFAULT_MODEL
    key = values.get("CKC_EVO_API_KEY")
    if not key or key.startswith("REPLACE_"):
        raise ValueError(f"Set CKC_EVO_API_KEY in {path} or the process environment")
    parsed = urlparse(url)
    if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1")):
        raise ValueError("API URL must use HTTPS, except for a loopback test server")
    if not parsed.netloc or not parsed.path.endswith("/chat/completions"):
        raise ValueError("CKC_EVO_API_URL must be a full /chat/completions endpoint")
    timeout = int(values.get("CKC_EVO_API_TIMEOUT") or "180")
    if timeout < 1:
        raise ValueError("CKC_EVO_API_TIMEOUT must be positive")
    return {"url": url, "model": model, "key": key, "timeout": timeout}


def complete(query, config):
    payload = {
        "model": config["model"],
        "messages": [{"role": "user", "content": query}],
        "stream": False,
    }
    try:
        reply = requests.post(config["url"], headers={
            "Authorization": "Bearer " + config["key"],
            "Content-Type": "application/json",
        }, json=payload, timeout=(10, config["timeout"]), allow_redirects=False)
        if 300 <= reply.status_code < 400:
            raise RuntimeError("Use the final chat/completions URL directly; redirects are disabled")
        if not reply.ok:
            raise RuntimeError(f"Model API returned HTTP {reply.status_code}")
        data = reply.json()
    except requests.RequestException as error:
        raise RuntimeError(f"Model API request failed: {type(error).__name__}") from None
    except ValueError:
        raise RuntimeError("Model API returned non-JSON content") from None
    try:
        choice = data["choices"][0]
        answer = choice["message"]["content"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("empty answer")
        if choice.get("finish_reason") == "length":
            raise ValueError("answer was truncated")
        return answer, {
            "endpoint": config["url"],
            "requested_model": config["model"],
            "model": data.get("model", config["model"]),
            "prompt_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
            "response_id": data.get("id"),
            "finish_reason": choice.get("finish_reason"),
            "usage": data.get("usage"),
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        }
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise RuntimeError(f"Model API returned an unusable completion: {error}") from None


def run_task(task, root, example_dir, output_dir, config, input_records=None, markdown_dir=None, *, template=None):
    query_file = output_dir / f"{task}_queries.jsonl"
    response_file = output_dir / f"{task}_responses.jsonl"
    parsed_file = output_dir / f"{task}_parsed.jsonl"
    builder = [sys.executable, str(root / BUILDERS[task]), "--root", str(root),
               "--input", str(input_records or example_dir / INPUTS[task]),
               "--output", str(query_file)]
    if markdown_dir is not None:
        builder.extend(("--markdown-dir", str(markdown_dir)))
    else:
        builder.extend(("--markdown-file", str(example_dir / "article.md")))
    if template is not None:
        builder.extend(("--template", str(template)))
    subprocess.run(builder, check=True)
    count = 0
    with query_file.open(encoding="utf-8") as queries, \
         response_file.open("w", encoding="utf-8") as responses, \
         parsed_file.open("w", encoding="utf-8") as parsed:
        for number, line in enumerate(queries, 1):
            if not line.strip():
                continue
            item = json.loads(line)
            answer, provenance = complete(item["query"], config)
            response_item = {**item, "answer": answer, "api_provenance": provenance}
            responses.write(json.dumps(response_item, ensure_ascii=False) + "\n")
            responses.flush()
            if task != "two_node":
                try:
                    records = parse_row(task, response_item)
                except (ValueError, json.JSONDecodeError) as error:
                    raise ValueError(f"{task} row {number}: response saved, parsing failed: {error}") from error
                for record in records:
                    parsed.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
    if task == "two_node":
        normalized_file = output_dir / "two_node_normalized.jsonl"
        subprocess.run([
            sys.executable, str(root / "scripts/03_training_data/two_node/prepare_crawl_results.py"),
            "--root", str(root), "--input", str(response_file), "--output", str(normalized_file),
        ], check=True)
        subprocess.run([
            sys.executable, str(root / "scripts/03_training_data/two_node/extract_reasoning.py"),
            "--root", str(root), "--input", str(normalized_file), "--output", str(parsed_file),
        ], check=True)
        parsed_count = sum(bool(line.strip()) for line in parsed_file.open(encoding="utf-8"))
        if parsed_count != count:
            raise ValueError(f"two_node: {count} responses but {parsed_count} parsed rows; review rejection logs")
    if task in ("global_best", "same_monomer_best"):
        subprocess.run([
            sys.executable,
            str(root / "scripts/02_structured_data/process_extraction_results.py"),
            "--root", str(root), "--task", task,
            "--input", str(parsed_file),
            "--output", str(output_dir / f"{task}_structured.jsonl"),
        ], check=True)
    print(f"{task}: {count} API responses; parsed output: {parsed_file}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Repository root; defaults to CKC_EVO_ROOT or script location")
    parser.add_argument("--env-file", type=Path, help="API settings file; defaults to <root>/.env")
    parser.add_argument("--output-dir", type=Path, default=Path("data/private/example_run"))
    parser.add_argument("--example", default=DEFAULT_EXAMPLE,
                        help="Real-literature example directory name under examples/real_literature, or an absolute directory")
    parser.add_argument("--input-records", type=Path,
                        help="Batch of global-best structured records; requires --markdown-dir and --tasks multi_node")
    parser.add_argument("--markdown-dir", type=Path,
                        help="Directory containing <meta_data.folder>.md for every batch record")
    parser.add_argument("--tasks", nargs="+", choices=tuple(BUILDERS),
                        default=("global_best", "same_monomer_best"), help="Defaults to the two extraction tasks")
    parser.add_argument("--two-node-template", type=Path, help="Your template for --tasks two_node")
    parser.add_argument("--multi-node-template", type=Path, help="Your template for --tasks multi_node")
    options = parser.parse_args()
    initial_env_file = absolute_path(options.env_file or ".env", root_path())
    root = configured_root(options.root, initial_env_file)
    env_file = absolute_path(options.env_file or ".env", root)
    output_dir = absolute_path(options.output_dir, root)
    selected = Path(options.example)
    example_dir = selected.resolve() if selected.is_absolute() else (root / "examples/real_literature" / selected).resolve()
    input_records = absolute_path(options.input_records, root) if options.input_records else None
    markdown_dir = absolute_path(options.markdown_dir, root) if options.markdown_dir else None
    templates = {}
    for task, path, flag in (("two_node", options.two_node_template, "--two-node-template"),
                             ("multi_node", options.multi_node_template, "--multi-node-template")):
        if task not in options.tasks:
            if path is not None:
                parser.error(f"{flag} requires selecting {task} with --tasks")
            continue
        if path is None:
            parser.error(f"The {task} task requires {flag}")
        template_path = absolute_path(path, root)
        try:
            read_reasoning_template(template_path)
        except (OSError, ValueError) as error:
            parser.error(f"{flag}: {error}")
        templates[task] = template_path
    if input_records is not None:
        if options.tasks != ["multi_node"]:
            parser.error("Batch input currently supports --tasks multi_node only")
        if not input_records.is_file():
            parser.error(f"Batch records not found: {input_records}")
        if markdown_dir is None or not markdown_dir.is_dir():
            parser.error("Batch input requires an existing --markdown-dir")
    else:
        if markdown_dir is not None:
            parser.error("--markdown-dir requires --input-records")
        if not (example_dir / "article.md").is_file():
            parser.error(f"Example article not found: {example_dir}")
        for task in options.tasks:
            if not (example_dir / INPUTS[task]).is_file():
                parser.error(f"Example input for {task} not found: {example_dir / INPUTS[task]}")
    try:
        config = api_config(env_file)
        output_dir.mkdir(parents=True, exist_ok=True)
        for task in options.tasks:
            run_task(task, root, example_dir, output_dir, config, input_records, markdown_dir,
                     template=templates.get(task))
        if "multi_node" in options.tasks:
            subprocess.run([
                sys.executable,
                str(root / "scripts/03_training_data/multi_node/split_reasoning.py"),
                "--root", str(root),
                "--input", str(output_dir / "multi_node_parsed.jsonl"),
                "--output", str(output_dir / "multi_node_split.jsonl"),
            ], check=True)
        reasoning_tasks = [task for task in options.tasks if task in ("two_node", "multi_node")]
        if reasoning_tasks:
            command = [sys.executable, str(root / "scripts/03_training_data/assemble_training_samples.py"),
                       "--root", str(root), "--output", str(output_dir / "training_candidates.jsonl")]
            if "multi_node" in reasoning_tasks:
                command.extend(("--her-output", str(output_dir / "her_prediction_candidates.jsonl")))
            for task in reasoning_tasks:
                if task == "multi_node":
                    command.extend(("--multi-node-split", str(output_dir / "multi_node_split.jsonl")))
                else:
                    command.extend(("--two-node", str(output_dir / "two_node_parsed.jsonl")))
            subprocess.run(command, check=True)
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()

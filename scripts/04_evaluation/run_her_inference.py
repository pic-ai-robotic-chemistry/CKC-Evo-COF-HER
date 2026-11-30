"""Run the frozen literature HER prompts with local weights or a chat endpoint."""
import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public_prompt_io import absolute_path, root_path


def local_responses(args, prompts):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    location = args.model
    if not Path(location).is_dir():
        if args.source == "modelscope":
            from modelscope import snapshot_download
            location = snapshot_download(location, revision=args.revision or "master")
        elif args.model.lower().endswith("/spark-chemistry-x1-13b"):
            from huggingface_hub import snapshot_download
            location = snapshot_download(repo_id=location, revision=args.revision)
    loading = {"trust_remote_code": args.trust_remote_code}
    model_options = {"device_map": args.device, "dtype": args.dtype, "use_safetensors": True}
    if Path(location).is_dir():
        folder = Path(location).resolve()
        config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        if config.get("model_type") == "spark":
            if not args.trust_remote_code:
                raise ValueError("Spark requires --trust-remote-code to load its custom Python modules")
            # Spark imports configuration_spark and its tokenizer as top-level modules.
            sys.path.insert(0, str(folder))
            model_options["attn_implementation"] = "eager"
    elif args.revision:
        loading["revision"] = args.revision
    tokenizer = AutoTokenizer.from_pretrained(location, **loading)
    if not tokenizer.chat_template:
        raise ValueError("This benchmark requires a tokenizer with a chat template")
    model = AutoModelForCausalLM.from_pretrained(location, **model_options, **loading).eval()
    spark = model.config.model_type == "spark"
    eos = 5 if spark else model.generation_config.eos_token_id
    if eos is None:
        eos = tokenizer.eos_token_id
    stops = [] if eos is None else ([eos] if isinstance(eos, int) else list(eos))
    pad = 0 if spark else tokenizer.pad_token_id
    limit = args.max_tokens or (8192 if spark else 1024)
    generation = {"do_sample": False, "num_beams": 1, "max_new_tokens": limit}
    if stops:
        generation.update(eos_token_id=stops, pad_token_id=pad if pad is not None else stops[0])
    with torch.inference_mode():
        for row in prompts:
            inputs = tokenizer.apply_chat_template(row["messages"], tokenize=True, return_dict=True,
                                                   return_tensors="pt", add_generation_prompt=True)
            inputs = inputs.to(model.device)
            output = model.generate(input_ids=inputs["input_ids"], attention_mask=inputs["attention_mask"],
                                    **generation)
            tokens = output[0, inputs["input_ids"].shape[1]:].tolist()
            stopped = bool(tokens and tokens[-1] in stops)
            if len(tokens) >= limit and not stopped:
                yield None, "length"
            else:
                content = tokenizer.decode(tokens[:-1] if stopped else tokens, skip_special_tokens=False)
                yield content.strip(), "stop"


def api_responses(args, prompts):
    with requests.Session() as client:
        key = os.environ.get("HER_EXPERT_API_KEY")
        if key:
            client.headers["Authorization"] = "Bearer " + key
        for row in prompts:
            payload = {"model": args.model, "messages": row["messages"], "temperature": 0, "stream": False}
            if args.max_tokens is not None:
                payload["max_tokens"] = args.max_tokens
            response = client.post(args.endpoint, json=payload, timeout=(10, args.timeout), allow_redirects=False)
            if 300 <= response.status_code < 400:
                raise ValueError("Use the final chat/completions URL directly; redirects are disabled")
            response.raise_for_status()
            choice = response.json()["choices"][0]
            reason = choice.get("finish_reason")
            content = choice["message"]["content"]
            if reason in ("length", "content_filter"):
                content = None
            elif content is not None and not isinstance(content, str):
                raise ValueError(f"Expected text for {row['sample_id']}")
            yield content, reason


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--endpoint", help="Use an OpenAI-compatible chat/completions endpoint")
    mode.add_argument("--source", choices=("huggingface", "modelscope"), help="Hub for local inference (default: huggingface)")
    parser.add_argument("--model", required=True, help="Model repository ID, local model directory, or served name")
    parser.add_argument("--revision", help="Model revision to download from the selected hub")
    parser.add_argument("--trust-remote-code", action="store_true", help="Allow custom Python code from the model")
    parser.add_argument("--device", default="auto", choices=("auto", "cpu", "cuda"))
    parser.add_argument("--dtype", default="auto", choices=("auto", "float32", "float16", "bfloat16"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--max-tokens", type=int, help="Optional completion token limit")
    args = parser.parse_args()
    if not args.endpoint and args.model.startswith(("https://www.modelscope.cn/models/", "https://modelscope.cn/models/")):
        if args.source == "huggingface":
            parser.error("A ModelScope URL requires --source modelscope")
        args.source = "modelscope"
        args.model = args.model.split("/models/", 1)[1].rstrip("/")
        if len(args.model.split("/")) != 2 or any(c in args.model for c in "?#"):
            parser.error("Use the main ModelScope model page URL or the owner/model ID")
    if args.max_tokens is not None and args.max_tokens < 1:
        parser.error("--max-tokens must be positive")
    if args.endpoint and (args.trust_remote_code or args.revision or args.device != "auto" or args.dtype != "auto"):
        parser.error("Model loading options apply to local inference only")
    if args.endpoint:
        endpoint = urlsplit(args.endpoint)
        loopback = endpoint.hostname in ("localhost", "127.0.0.1", "::1")
        if (not endpoint.hostname or endpoint.username is not None or
                not (endpoint.scheme == "https" or (endpoint.scheme == "http" and loopback))):
            parser.error("Use HTTPS for remote endpoints; HTTP is allowed only on loopback")
    elif args.trust_remote_code and not Path(args.model).is_dir():
        if args.source == "modelscope":
            parser.error("For custom ModelScope models, use a reviewed local Git checkout at a fixed commit")
        if not re.fullmatch(r"[a-fA-F0-9]{40}", args.revision or ""):
            parser.error("Remote custom model code requires --revision with the full reviewed commit SHA")
    root = root_path(args.root)
    output = absolute_path(args.output, root)
    if output.exists():
        parser.error("Choose a new output file for this run")
    source = root / "data/test/her_literature_90_inputs.jsonl"
    prompts = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    if len(prompts) != 90 or len({row["sample_id"] for row in prompts}) != 90:
        parser.error("Expected 90 unique literature HER questions")
    output.parent.mkdir(parents=True, exist_ok=True)
    responses = api_responses(args, prompts) if args.endpoint else local_responses(args, prompts)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        pending = Path(scratch) / "predictions.jsonl"
        with pending.open("w", encoding="utf-8", newline="\n") as writer:
            for row, (content, reason) in zip(prompts, responses, strict=True):
                result = {"sample_id": row["sample_id"], "model": args.model, "response": content,
                          "finish_reason": reason}
                writer.write(json.dumps(result, ensure_ascii=False) + "\n")
        pending.replace(output)
    print(f"Wrote {len(prompts)} model responses to {output}")


if __name__ == "__main__":
    main()

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from public_prompt_io import absolute_path, root_path


STRUCTURED_KEYS = (
    "meta_data", "type", "COF_type", "step1", "step2", "index",
    "photocatalyst", "monomer", "synthesis_condition",
    "structural_characterization", "photocatalytic_hydrogen_evolution", "labels",
)
PROVENANCE_KEYS = (
    "source", "query_md5", "create_time", "update_time",
    "completion_tokens", "prompt_tokens",
)


def source_rows(path):
    with path.open(encoding="utf-8-sig") as reader:
        first = reader.read(1)
        while first and first.isspace():
            first = reader.read(1)
        reader.seek(0)
        if first == "[":
            rows = json.load(reader)
            if not isinstance(rows, list):
                raise ValueError("JSON input must be an object array")
            for number, row in enumerate(rows, 1):
                yield number, row
        else:
            for number, line in enumerate(reader, 1):
                if not line.strip():
                    continue
                try:
                    yield number, json.loads(line)
                except json.JSONDecodeError as error:
                    yield number, {"_invalid_json": str(error)}


def normalize(row):
    if not isinstance(row, dict):
        raise ValueError("crawler row must be an object")
    if "_invalid_json" in row:
        raise ValueError(row["_invalid_json"])
    answer = row.get("answer") or row.get("response")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("missing answer text")
    structured = {key: row[key] for key in STRUCTURED_KEYS if key in row}
    metadata = structured.get("meta_data")
    if not isinstance(metadata, dict) or not metadata.get("doi"):
        raise ValueError("missing source DOI")
    if not isinstance(structured.get("labels"), dict):
        raise ValueError("missing source labels")
    if not structured.get("photocatalyst") or not structured.get("monomer"):
        raise ValueError("missing COF identity or monomers")
    provenance = {key: row[key] for key in PROVENANCE_KEYS if row.get(key) is not None}
    provenance["response_sha256"] = hashlib.sha256(answer.encode("utf-8")).hexdigest()
    if isinstance(row.get("api_provenance"), dict):
        provenance["api"] = row["api_provenance"]
    result = {**structured, "answer": answer, "crawl_provenance": provenance}
    if isinstance(row.get("query"), str):
        result["query"] = row["query"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Repository root for relative paths")
    parser.add_argument("--input", required=True, type=Path, help="Crawler JSONL or JSON object array")
    parser.add_argument("--output", required=True, type=Path, help="Private normalized JSONL")
    args = parser.parse_args()
    root = root_path(args.root)
    source, output = absolute_path(args.input, root), absolute_path(args.output, root)
    if source == output:
        parser.error("Input and output must differ")
    normalized, rejections = [], []
    try:
        for number, row in source_rows(source):
            try:
                normalized.append(normalize(row))
            except (ValueError, TypeError) as error:
                rejections.append({"line": number, "reason": str(error)})
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as writer:
        for row in normalized:
            writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    rejected = output.with_name(output.stem + "_rejections.jsonl")
    with rejected.open("w", encoding="utf-8") as writer:
        for row in rejections:
            writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(normalized)} normalized crawler rows and {len(rejections)} rejections")


if __name__ == "__main__":
    main()

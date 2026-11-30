import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from public_prompt_io import absolute_path, root_path

STAGES = ("crystallinity", "BET", "HER_performance", "comprehensive_analysis")


def normalize(row):
    original = row.get("original_data")
    task = row.get("task_type")
    if not isinstance(original, dict):
        raise ValueError("missing original_data")
    if task not in STAGES:
        raise ValueError("unknown task_type")
    if not isinstance(row.get("reason"), str) or not row["reason"].strip():
        raise ValueError("missing reasoning")
    if not str(row.get("target") or "").strip():
        raise ValueError("missing target")
    canonical = json.dumps(original, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    source_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    chain_id = hashlib.sha256((source_hash + ":multi_node").encode("utf-8")).hexdigest()[:32]
    return {
        **row,
        "source_record_sha256": source_hash,
        "chain_id": chain_id,
        "stage_index": STAGES.index(task) + 1,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--input", required=True, type=Path, help="Historical step-3 JSONL")
    parser.add_argument("--output", required=True, type=Path, help="Normalized private JSONL")
    args = parser.parse_args()
    root = root_path(args.root)
    source = absolute_path(args.input, root)
    output = absolute_path(args.output, root)
    if source == output:
        parser.error("Input and output must differ")
    rows, rejections = [], []
    with source.open(encoding="utf-8") as reader:
        for line_number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                rows.append(normalize(json.loads(line)))
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                rejections.append({"line": line_number, "reason": str(error)})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as writer:
        for row in rows:
            writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    rejected = output.with_name(output.stem + "_rejections.jsonl")
    with rejected.open("w", encoding="utf-8") as writer:
        for row in rejections:
            writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Normalized {len(rows)} historical stage rows; rejected {len(rejections)}")


if __name__ == "__main__":
    main()

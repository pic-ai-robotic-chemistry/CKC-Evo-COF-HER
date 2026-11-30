import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from parse_model_responses import parse_row
from public_prompt_io import absolute_path, root_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Repository root for relative paths")
    parser.add_argument("--input", required=True, type=Path, help="Normalized two-node JSONL")
    parser.add_argument("--output", required=True, type=Path, help="Private parsed reasoning JSONL")
    args = parser.parse_args()
    root = root_path(args.root)
    source, output = absolute_path(args.input, root), absolute_path(args.output, root)
    if source == output:
        parser.error("Input and output must differ")
    records, rejections = [], []
    with source.open(encoding="utf-8") as reader:
        for number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                parsed = parse_row("two_node", row)
                for item in parsed:
                    if row.get("crawl_provenance"):
                        item["response_provenance"] = row["crawl_provenance"]
                records.extend(parsed)
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                rejections.append({"line": number, "reason": str(error)})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as writer:
        for row in records:
            writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    rejected = output.with_name(output.stem + "_rejections.jsonl")
    with rejected.open("w", encoding="utf-8") as writer:
        for row in rejections:
            writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} two-node reasoning rows and {len(rejections)} rejections")


if __name__ == "__main__":
    main()

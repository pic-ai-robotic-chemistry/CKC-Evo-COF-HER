"""Run title/abstract screening queries through the configured compatible API."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public_prompt_io import absolute_path
from run_example import api_config, complete, configured_root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--input", required=True, type=Path, help="Private query JSONL")
    parser.add_argument("--output", required=True, type=Path, help="Private model-response JSONL")
    args = parser.parse_args()
    default_root = Path(__file__).resolve().parents[2]
    initial_env = absolute_path(args.env_file or ".env", args.root or default_root)
    root = configured_root(args.root, initial_env)
    env_file = absolute_path(args.env_file or ".env", root)
    source, output = absolute_path(args.input, root), absolute_path(args.output, root)
    if source == output:
        parser.error("Input and output must differ")
    config = api_config(env_file)
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with source.open(encoding="utf-8-sig") as reader, output.open("w", encoding="utf-8") as writer:
        for number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            query = row.get("query")
            if not isinstance(query, str) or not query.strip():
                raise ValueError(f"line {number}: missing query")
            answer, provenance = complete(query, config)
            writer.write(json.dumps({**row, "response": answer, "api_provenance": provenance}, ensure_ascii=False) + "\n")
            writer.flush()
            count += 1
    print(f"Wrote {count} model responses")


if __name__ == "__main__":
    main()

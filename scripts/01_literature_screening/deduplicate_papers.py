"""Freeze one screening row per DOI; withhold conflicting duplicate decisions."""

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public_prompt_io import absolute_path, root_path


DOI_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.I)


def normalize_doi(value):
    return DOI_PREFIX.sub("", str(value or "").strip()).strip().lower()


def signature(row):
    return (row.get("screening_decision"), row.get("her_evidence"),
            tuple(sorted(str(item).strip().casefold() for item in row.get("reaction_types", []))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = root_path(args.root)
    source, output = absolute_path(args.input, root), absolute_path(args.output, root)
    if source == output:
        parser.error("Input and output must differ")
    groups = defaultdict(list)
    rejections = []
    with source.open(encoding="utf-8-sig") as reader:
        for number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("decision row must be an object")
                doi = normalize_doi(row.get("doi"))
                if not doi:
                    raise ValueError("missing DOI")
                if row.get("screening_decision") not in ("cof_photocatalysis", "outside_domain"):
                    raise ValueError("invalid screening decision")
                if not isinstance(row.get("reaction_types"), list) or not all(
                    isinstance(item, str) for item in row["reaction_types"]
                ):
                    raise ValueError("reaction_types must be a string list")
                row["doi"] = doi
                groups[doi].append((number, row))
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                rejections.append({"line": number, "reason": str(error)})
    papers, conflicts = [], []
    for doi, entries in groups.items():
        if len({signature(row) for _, row in entries}) != 1:
            conflicts.append({"doi": doi, "lines": [number for number, _ in entries],
                              "reason": "conflicting decisions or reaction types"})
            continue
        paper = dict(entries[0][1])
        paper["duplicate_count"] = len(entries)
        paper["source_lines"] = [number for number, _ in entries]
        papers.append(paper)
    output.parent.mkdir(parents=True, exist_ok=True)
    for path, items in (
        (output, papers),
        (output.with_name(output.stem + "_conflicts.jsonl"), conflicts),
        (output.with_name(output.stem + "_rejections.jsonl"), rejections),
    ):
        with path.open("w", encoding="utf-8") as writer:
            for item in items:
                writer.write(json.dumps(item, ensure_ascii=False) + "\n")
    report = {"unique_papers": len(papers), "conflicting_dois": len(conflicts),
              "invalid_rows": len(rejections),
              "cof_photocatalysis": sum(row["screening_decision"] == "cof_photocatalysis" for row in papers),
              "explicit_her": sum(row["her_evidence"] == "explicit" for row in papers),
              "possible_her": sum(row["her_evidence"] == "possible" for row in papers)}
    output.with_name(output.stem + "_counts.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()

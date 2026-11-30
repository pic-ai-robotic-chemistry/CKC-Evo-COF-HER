"""Parse historical [可以归类]/<final_result> screening model responses."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public_prompt_io import absolute_path, root_path


TAG = re.compile(r"\[(可以归类|无法归类)\]")
FINAL = re.compile(r"<final_result>\s*(.*?)\s*</final_result>", re.I | re.S)
HER = re.compile(r"产氢|hydrogen\s+evolution|h[₂2]\s+evolution", re.I)
WATER = re.compile(r"全解水|overall\s+water\s+splitting", re.I)


def parse(row):
    if not isinstance(row, dict):
        raise ValueError("response row must be an object")
    doi = str(row.get("doi") or (row.get("meta_data") or {}).get("doi") or "").strip()
    answer = row.get("response") or row.get("answer")
    if not doi or not isinstance(answer, str) or not answer.strip():
        raise ValueError("missing DOI or model response")
    tags = set(TAG.findall(answer))
    if len(tags) != 1:
        raise ValueError("missing or conflicting decision tag")
    match = FINAL.search(answer)
    if not match:
        raise ValueError("missing <final_result>")
    decision = "cof_photocatalysis" if "可以归类" in tags else "outside_domain"
    reaction_types = []
    evidence = None
    if decision == "cof_photocatalysis":
        try:
            result = json.loads(match.group(1))
        except json.JSONDecodeError as error:
            raise ValueError(f"invalid final_result JSON: {error}") from error
        if not isinstance(result, dict):
            raise ValueError("final_result must be an object")
        raw = result.get("光催化反应类型")
        if isinstance(raw, str):
            reaction_types = [raw.strip()] if raw.strip() else []
        elif isinstance(raw, list) and all(isinstance(item, str) for item in raw):
            reaction_types = [item.strip() for item in raw if item.strip()]
        if not reaction_types:
            raise ValueError("missing photocatalytic reaction type")
        evidence = result.get("判定依据") or result.get("主要研究突破点")
    else:
        evidence = match.group(1).strip()
    joined = " ".join(reaction_types)
    her_evidence = "explicit" if HER.search(joined) else "possible" if WATER.search(joined) else "none"
    return {
        "doi": doi, "file_name": row.get("file_name"), "folder": row.get("folder"),
        "title": row.get("title"), "abstract": row.get("abstract"),
        "screening_decision": decision, "reaction_types": reaction_types,
        "her_evidence": her_evidence, "decision_evidence": evidence,
        "response_sha256": hashlib.sha256(answer.encode("utf-8")).hexdigest(),
        "api_provenance": row.get("api_provenance"),
        "review_status": "pending_paper_review",
    }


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
    records, rejections = [], []
    with source.open(encoding="utf-8-sig") as reader:
        for number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                records.append(parse(json.loads(line)))
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                rejections.append({"line": number, "reason": str(error)})
    output.parent.mkdir(parents=True, exist_ok=True)
    for path, items in ((output, records),
                        (output.with_name(output.stem + "_rejections.jsonl"), rejections)):
        with path.open("w", encoding="utf-8") as writer:
            for item in items:
                writer.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} decisions and {len(rejections)} rejections")


if __name__ == "__main__":
    main()

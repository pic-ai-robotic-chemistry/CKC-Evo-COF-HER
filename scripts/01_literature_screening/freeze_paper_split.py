"""Join an approved HER-paper manifest to deduplicated screening results.

The manifest is a required human-reviewed input, never inferred from a model
response. With --require-manuscript-counts the paper's 1257/268/211/43/14
quantities become a release gate.
"""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public_prompt_io import absolute_path, root_path
from deduplicate_papers import normalize_doi


SPLITS = {"train", "test", "excluded"}
EXPECTED = {"domain_papers": 1257, "her_papers": 268,
            "train": 211, "test": 43, "excluded": 14}


def read_jsonl(path):
    with path.open(encoding="utf-8-sig") as reader:
        for number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path.name} line {number}: {error}") from error
            if not isinstance(row, dict):
                raise ValueError(f"{path.name} line {number}: expected object")
            yield number, row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--papers", required=True, type=Path, help="Deduplicated paper-level screening JSONL")
    parser.add_argument("--manifest", required=True, type=Path, help="Approved HER DOI/split/evidence JSONL")
    parser.add_argument("--output", required=True, type=Path, help="Frozen HER paper-level JSONL")
    parser.add_argument("--require-manuscript-counts", action="store_true")
    args = parser.parse_args()
    root = root_path(args.root)
    papers = absolute_path(args.papers, root)
    manifest = absolute_path(args.manifest, root)
    output = absolute_path(args.output, root)
    if len({papers, manifest, output}) != 3:
        parser.error("Papers, manifest and output paths must differ")
    try:
        by_doi = {}
        domain_count = 0
        for number, row in read_jsonl(papers):
            doi = normalize_doi(row.get("doi"))
            if not doi or doi in by_doi:
                raise ValueError(f"papers line {number}: missing or duplicate DOI")
            if row.get("screening_decision") not in ("cof_photocatalysis", "outside_domain"):
                raise ValueError(f"papers line {number}: invalid screening decision")
            row["doi"] = doi
            by_doi[doi] = row
            domain_count += row["screening_decision"] == "cof_photocatalysis"
        frozen, seen = [], set()
        for number, row in read_jsonl(manifest):
            doi = normalize_doi(row.get("doi"))
            split = row.get("split")
            if not doi or doi in seen:
                raise ValueError(f"manifest line {number}: missing or duplicate DOI")
            seen.add(doi)
            if split not in SPLITS:
                raise ValueError(f"manifest line {number}: split must be train/test/excluded")
            if row.get("review_status") != "approved" or not str(row.get("decision_evidence") or "").strip():
                raise ValueError(f"manifest line {number}: missing approval or evidence")
            if split == "excluded" and not str(row.get("exclusion_reason") or "").strip():
                raise ValueError(f"manifest line {number}: excluded paper needs an exclusion reason")
            source = by_doi.get(doi)
            if source is None or source["screening_decision"] != "cof_photocatalysis":
                raise ValueError(f"manifest line {number}: DOI absent from approved domain corpus")
            frozen.append({**source, "doi": doi, "split": split,
                           "split_review_status": "approved",
                           "split_decision_evidence": row["decision_evidence"],
                           "exclusion_reason": row.get("exclusion_reason")})
        counts = Counter(row["split"] for row in frozen)
        report = {"screened_papers": len(by_doi), "domain_papers": domain_count,
                  "her_papers": len(frozen), **{split: counts[split] for split in ("train", "test", "excluded")},
                  "papers_sha256": hashlib.sha256(papers.read_bytes()).hexdigest(),
                  "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest()}
        if args.require_manuscript_counts:
            mismatches = {key: (report[key], expected) for key, expected in EXPECTED.items()
                          if report[key] != expected}
            if mismatches:
                raise ValueError(f"manuscript count mismatch: {mismatches}")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as writer:
        for row in frozen:
            writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    output.with_name(output.stem + "_counts.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Check the released COF JSONL views, HER grades and test DOI overlap.

Run without arguments to verify the structured data in this repository.
"""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path


SPLITS = ("train", "test", "excluded")
LABELS = ("low", "medium", "high", "unclassified")
VIEWS = ("cof_all_records.jsonl", "cof_quantified_photocatalytic_her.jsonl",
         "cof_her_classification.jsonl")


def normalize_doi(value: object) -> str:
    doi = str(value or "").strip().lower().replace("\\/", "/")
    for prefix in ("https://doi.org/", "http://doi.org/", "doi::", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix):]
            break
    return doi.strip()


def her_label(rate_mmol_g_h: object) -> str:
    try:
        rate = Decimal(str(rate_mmol_g_h))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid HER rate: {rate_mmol_g_h!r}") from exc
    if not rate.is_finite() or rate < 0:
        raise ValueError(f"invalid HER rate: {rate_mmol_g_h!r}")
    if rate <= 5:
        return "low"
    if rate <= 20:
        return "medium"
    return "high"


def verify_papers(rows):
    papers = {}
    for line_number, row in enumerate(rows, 2):
        doi = normalize_doi(row.get("doi"))
        split = str(row.get("split") or "").strip().lower()
        chemistry = str(row.get("chemistry") or "").strip().lower()
        if not doi:
            raise ValueError(f"paper row {line_number}: missing DOI")
        if doi in papers:
            raise ValueError(f"duplicate DOI in paper splits: {doi}")
        if split not in SPLITS:
            raise ValueError(f"paper row {line_number}: invalid split {split!r}")
        if chemistry not in {"aldehyde_amine", "other", "unprocessed"}:
            raise ValueError(f"paper row {line_number}: invalid chemistry {chemistry!r}")
        papers[doi] = (split, chemistry)
    return papers


def read_jsonl(path: Path):
    with path.open(encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            obj = json.loads(line)
            if not isinstance(obj, dict):
                raise ValueError(f"record line {line_number}: expected JSON object")
            yield obj


def verify_dataset(paper_splits: Path, records: Path):
    with paper_splits.open(newline="", encoding="utf-8-sig") as source:
        papers = verify_papers(csv.DictReader(source))
    paper_counts = {key: 0 for key in SPLITS}
    chemistry_counts = {}
    for split, chemistry in papers.values():
        paper_counts[split] += 1
        key = (chemistry, split)
        chemistry_counts[key] = chemistry_counts.get(key, 0) + 1

    label_counts = {key: 0 for key in LABELS}
    seen_record_ids = set()
    record_count = 0
    for row in read_jsonl(records):
        record_id = str(row.get("record_id") or "").strip()
        doi = normalize_doi(row.get("doi"))
        if not record_id or record_id in seen_record_ids:
            raise ValueError(f"missing or duplicate record_id: {record_id!r}")
        seen_record_ids.add(record_id)
        if papers.get(doi, (None, None))[0] != "train":
            raise ValueError(f"record {record_id} DOI is not in train split")
        rate = row.get("her_mmol_g_h")
        label = str(row.get("her_label") or "").strip().lower()
        if rate is None or str(rate).strip() == "":
            if label:
                raise ValueError(f"record {record_id} has label without usable rate")
            label_counts["unclassified"] += 1
        else:
            expected_label = her_label(rate)
            if label != expected_label:
                raise ValueError(f"record {record_id} HER label mismatch: {label!r} vs {expected_label!r}")
            label_counts[label] += 1
        record_count += 1

    return {"papers": paper_counts, "records": record_count, "labels": label_counts}


def index_by_id(path, key="record_id"):
    indexed = {}
    for row in read_jsonl(path):
        record_id = row.get(key)
        if not isinstance(record_id, str) or not record_id.strip() or record_id in indexed:
            raise ValueError(f"{path.name}: missing or duplicate {key}: {record_id!r}")
        indexed[record_id] = row
    return indexed


def verify_release(data_dir, test_dir):
    all_rows, quantified, classified = [index_by_id(data_dir / name) for name in VIEWS]
    expected_quantified, expected_classified = {}, {}
    counts = dict.fromkeys(LABELS, 0)
    structured_dois = set()
    materials = set()
    for key, record in all_rows.items():
        doi = normalize_doi(record["source"]["doi"])
        if not doi.startswith("10.") or "/" not in doi:
            raise ValueError(f"{key}: missing or invalid source DOI")
        structured_dois.add(doi)
        materials.add(record["material_id"])
        her = record["her"]
        flag = her["has_quantified_photocatalytic_her"]
        if type(flag) is not bool:
            raise ValueError(f"{key}: quantified HER flag must be boolean")
        if flag:
            expected_quantified[key] = record
        grade = her["grade"]
        if grade is None:
            counts["unclassified"] += 1
            continue
        if grade not in LABELS[:3] or not flag or not her["measurements"]:
            raise ValueError(f"{key}: missing classification evidence or unknown grade")
        eligible = []
        for measurement in her["measurements"]:
            if measurement.get("grade") is None:
                continue
            if (measurement["measurement_type"] != "mass_specific_rate"
                    or measurement["unit"] != "μmol g⁻¹ h⁻¹"
                    or measurement["mass_basis"] not in (None, "catalyst", "COF")
                    or measurement["grade"] != grade):
                raise ValueError(f"{key}: incompatible classified measurement")
            expected = her_label(Decimal(str(measurement["value"])) / 1000)
            if expected != grade:
                raise ValueError(f"{key}: measured HER rate disagrees with {grade}")
            eligible.append(measurement)
        if not eligible:
            raise ValueError(f"{key}: no rate supports the classification")
        expected_classified[key] = record
        counts[grade] += 1
    if quantified != expected_quantified or classified != expected_classified:
        raise ValueError("HER subset membership or record contents differ from the full dataset")
    summary = json.loads((data_dir / "schema_summary.json").read_text(encoding="utf-8"))
    sizes = dict(zip(VIEWS, map(len, (all_rows, quantified, classified)), strict=True))
    if (sizes != summary["dataset_counts"] or
            {k: counts[k] for k in LABELS[:3]} != summary["her_classification_counts"] or
            len(materials) != summary["material_identity_groups"]):
        raise ValueError("Computed release counts disagree with schema_summary.json")

    sources = index_by_id(test_dir / "her_literature_90_sources.jsonl", "sample_id")
    questions = index_by_id(test_dir / "her_literature_90_inputs.jsonl", "sample_id")
    gold = index_by_id(test_dir / "her_literature_90_gold.jsonl", "sample_id")
    if len(questions) != 90 or sources.keys() != questions.keys() or gold.keys() != questions.keys():
        raise ValueError("Literature benchmark questions, answers and sources must cover the same 90 IDs")
    located = [normalize_doi(row["doi"]) for row in sources.values() if row["doi"] is not None]
    if any(not doi.startswith("10.") or "/" not in doi for doi in located):
        raise ValueError("Invalid test DOI; use null for missing source")
    overlaps = sorted(set(located) & structured_dois)
    return {
        "dataset_counts": sizes, "material_identity_groups": len(materials),
        "structured_dois": len(structured_dois), "her_grade_counts": counts,
        "literature_test_rows_with_doi": len(located),
        "literature_test_rows_without_doi": len(sources) - len(located),
        "literature_test_distinct_dois": len(set(located)),
        "test_doi_overlap_with_structured_data": overlaps,
    }


def main():
    import os
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Repository root for relative paths")
    parser.add_argument("--paper-splits", type=Path, help="Optional approved paper split CSV for a custom flat dataset")
    parser.add_argument("--records", type=Path, help="Optional custom flat JSONL, paired with --paper-splits")
    args = parser.parse_args()
    if (args.paper_splits is None) != (args.records is None):
        parser.error("--paper-splits and --records must be provided together")
    root = Path(args.root or os.environ.get("CKC_EVO_ROOT") or Path(__file__).resolve().parent).expanduser().resolve()
    try:
        if args.records is not None:
            report = verify_dataset(root / args.paper_splits, root / args.records)
        else:
            report = verify_release(root / "data/structured", root / "data/test")
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report.get("test_doi_overlap_with_structured_data"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

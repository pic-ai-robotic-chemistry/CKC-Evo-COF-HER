import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from public_prompt_io import absolute_path, root_path

LABELS = {"\u4f4e": "low", "\u4e2d": "medium", "\u9ad8": "high",
          "low": "low", "medium": "medium", "high": "high"}
STAGES = ("crystallinity", "BET", "HER_performance", "comprehensive_analysis")
INTRO = {
    "monomer_structure_and_DA": "Monomer structure and connectivity:",
    "synthetic_conditions_effect": "Synthesis conditions:",
    "crystallinity_reason": "Crystallinity:",
    "morphology_reason": "Morphology:",
    "BET_reason": "BET surface area:",
    "bandgap_vb_cb_reason": "Band gap and band edges:",
    "her_reason": "HER mechanism:",
    "final_conclusion": "Integrated conclusion:",
}
TAGS = {
    "crystallinity": ("monomer_structure_and_DA", "synthetic_conditions_effect", "crystallinity_reason"),
    "BET": ("monomer_structure_and_DA", "synthetic_conditions_effect", "morphology_reason", "BET_reason"),
    "HER_performance": (
        "monomer_structure_and_DA", "synthetic_conditions_effect",
        "crystallinity_reason", "morphology_reason", "BET_reason",
        "bandgap_vb_cb_reason", "her_reason",
    ),
    "comprehensive_analysis": tuple(INTRO),
}


def value(record, *keys):
    for key in keys:
        if not isinstance(record, dict):
            return None
        record = record.get(key)
    return record


def valid(item):
    return item is not None and str(item).strip().upper() not in ("", "-", "N/A", "NONE", "NULL")


def label(item):
    if isinstance(item, dict):
        item = item.get("label", item.get("normalized_value"))
    return LABELS.get(str(item).strip().lower())


def split_row(row):
    original = row.get("original_data")
    if not isinstance(original, dict):
        raise ValueError("missing original_data")
    metadata = row.get("meta_data") or original.get("meta_data") or {}
    if not metadata.get("doi"):
        raise ValueError("missing DOI")
    canonical = json.dumps(original, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    source_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    chain_id = hashlib.sha256((source_hash + ":multi_node").encode("utf-8")).hexdigest()[:32]
    crystallinity = value(original, "structural_characterization", "degree_of_crystallinity", "value")
    bet = value(original, "structural_characterization", "BET", "value")
    morphology = value(original, "structural_characterization", "morphology", "value")
    bandgap = value(original, "structural_characterization", "band_gap", "value")
    her = value(original, "photocatalytic_hydrogen_evolution", "HER", "value")
    bet_label = label(value(original, "labels", "BET_label"))
    her_label = label(value(original, "labels", "HER_label"))
    eligible = {
        "crystallinity": valid(crystallinity),
        "BET": valid(bet) and valid(morphology) and bet_label is not None,
        "HER_performance": valid(her) and her_label is not None,
        "comprehensive_analysis": all(map(valid, (crystallinity, bet, bandgap, morphology))) and her_label is not None,
    }
    targets = {
        "crystallinity": crystallinity,
        "BET": bet_label,
        "HER_performance": her_label,
        "comprehensive_analysis": her_label,
    }
    result = []
    for index, task in enumerate(STAGES, 1):
        if not eligible[task]:
            continue
        fields = TAGS[task]
        if task == "HER_performance":
            fields = tuple(tag for tag in fields if (
                (tag != "crystallinity_reason" or eligible["crystallinity"])
                and (tag != "morphology_reason" or valid(morphology))
                and (tag != "BET_reason" or eligible["BET"])
                and (tag != "bandgap_vb_cb_reason" or valid(bandgap))
            ))
        if any(not isinstance(row.get(tag), str) or not row[tag].strip() for tag in fields):
            raise ValueError(f"missing reasoning segment for {task}")
        reason = "\n\n".join(f"{INTRO[tag]}\n{row[tag].strip()}" for tag in fields)
        target_tag = {
            "crystallinity": "degree_of_crystallinity_label",
            "BET": "BET_Label",
            "HER_performance": "HER_Label",
            "comprehensive_analysis": "HER_Label",
        }[task]
        target = str(targets[task]).strip()
        reason += f"\n\nConclusion: <{target_tag}>{target}</{target_tag}>."
        result.append({
            "original_data": original,
            "meta_data": metadata,
            "reason": reason,
            "target": target,
            "task_type": task,
            "chain_id": chain_id,
            "stage_index": index,
            "source_record_sha256": source_hash,
        })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--input", required=True, type=Path, help="Parsed multi-node response JSONL")
    parser.add_argument("--output", required=True, type=Path, help="Private split JSONL")
    args = parser.parse_args()
    root = root_path(args.root)
    source = absolute_path(args.input, root)
    output = absolute_path(args.output, root)
    if source == output:
        parser.error("Input and output must differ")
    records, rejections = [], []
    with source.open(encoding="utf-8") as reader:
        for number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                records.extend(split_row(json.loads(line)))
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                rejections.append({"line": number, "reason": str(error)})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as writer:
        for record in records:
            writer.write(json.dumps(record, ensure_ascii=False) + "\n")
    rejected = output.with_name(output.stem + "_rejections.jsonl")
    with rejected.open("w", encoding="utf-8") as writer:
        for rejection in rejections:
            writer.write(json.dumps(rejection, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} split reasoning records and {len(rejections)} rejections")


if __name__ == "__main__":
    main()

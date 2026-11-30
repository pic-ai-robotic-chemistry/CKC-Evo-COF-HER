import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public_prompt_io import absolute_path, root_path


def value(item):
    return item.get("value") if isinstance(item, dict) else item


def clean(item):
    text = str(value(item) if item is not None else "").strip()
    return "" if text.lower() in ("", "-", "n/a", "none", "null") else text


def her_rate(raw):
    """Return (μmol g^-1 h^-1, original unit, reason) without guessing mass."""
    text = clean(raw).translate(str.maketrans({"⁻": "-", "−": "-", "¹": "1", "μ": "u", "µ": "u"}))
    match = re.search(r"(?<!\d)(\d+(?:\.\d+)?)\s*(mmol|umol)\b", text, re.I)
    if not match:
        return None, None, "unrecognized_her_rate_or_unit"
    unit = match.group(2).lower()
    if not re.search(r"(?:/\s*g\b|\bg\s*\^?\s*-1(?!\d))", text, re.I):
        return None, unit, "missing_mass_denominator"
    if not re.search(r"(?:/\s*h\b|(?<![A-Za-z])h\s*\^?\s*-1(?!\d))", text, re.I):
        return None, unit, "missing_time_denominator"
    amount = float(match.group(1)) * (1000 if unit == "mmol" else 1)
    return amount, unit, None


def her_class(rate):
    if rate is None:
        return "unclassified"
    return "low" if rate <= 5000 else "medium" if rate <= 20000 else "high"


def stable_id(task, doi, material, condition):
    canonical = json.dumps([task, doi.lower(), material, condition], ensure_ascii=False,
                           sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]


def metadata(row):
    meta = row.get("meta_data")
    if not isinstance(meta, dict) or not clean(meta.get("doi")):
        raise ValueError("missing source DOI")
    return meta


def global_record(row):
    meta = metadata(row)
    if any(str(row.get(key, "")).strip().lower() == "no" for key in ("step1", "step2")):
        raise ValueError("screening_decision_no")
    material = clean(row.get("photocatalyst"))
    if not material or not isinstance(row.get("monomer"), dict):
        raise ValueError("missing photocatalyst or monomers")
    her = row.get("photocatalytic_hydrogen_evolution")
    if not isinstance(her, dict):
        raise ValueError("missing photocatalytic_hydrogen_evolution")
    raw = clean(her.get("HER"))
    rate, unit, reason = her_rate(raw)
    result = dict(row)
    labels = dict(row.get("labels") or {})
    labels["HER_label"] = {
        "raw_value": raw or None, "original_unit_type": unit,
        "converted_value_umol_h_g": rate,
        "target_unit": "μmol g^-1 h^-1", "label": her_class(rate),
    }
    if reason:
        labels["HER_label"]["reason"] = reason
    structure = row.get("structural_characterization") or {}
    bet_raw = clean(structure.get("BET")) if isinstance(structure, dict) else ""
    bet_normalized = bet_raw.translate(str.maketrans({"⁻": "-", "−": "-", "¹": "1"}))
    bet_match = re.search(r"(?<!\d)(\d+(?:\.\d+)?)\s*m(?:²|2|\^2)\s*(?:/\s*g\b|g\s*\^?\s*-1(?!\d))", bet_normalized, re.I)
    if bet_match:
        bet = float(bet_match.group(1))
        labels["BET_label"] = {"raw_value": bet_raw, "parsed_value": bet,
                               "unit": "m²/g", "label": "low" if bet < 478.50 else "medium" if bet <= 1269.20 else "high"}
    else:
        labels["BET_label"] = {"raw_value": bet_raw or None, "parsed_value": None,
                               "unit": "m²/g", "label": "unclassified",
                               "reason": "unrecognized_bet_area_or_unit"}
    result["labels"] = labels
    result["record_id"] = stable_id("global_best", meta["doi"], material,
                                    {"synthesis": row.get("synthesis_condition"), "HER": her})
    result["extraction_view"] = "global_best"
    return result


def same_monomer_candidates(row):
    meta = metadata(row)
    if str(row.get("step1", "")).strip().lower() == "no":
        raise ValueError("screening_decision_no")
    entry = row.get("step3_entry")
    if not isinstance(entry, dict) or not clean(entry.get("cof_name")):
        raise ValueError("missing step3_entry or COF name")
    monomers = entry.get("monomer")
    if not isinstance(monomers, dict):
        raise ValueError("missing monomers")
    names = sorted(clean(item.get("name")) for item in monomers.values() if isinstance(item, dict) and clean(item.get("name")))
    if len(names) < 2:
        raise ValueError("fewer than two named monomers")
    reactions = entry.get("catalytic_performance")
    if not isinstance(reactions, list):
        raise ValueError("missing catalytic_performance list")
    candidates, excluded = [], []
    for index, reaction in enumerate(reactions):
        if not isinstance(reaction, dict):
            excluded.append({"reason": "invalid_reaction_entry", "reaction_index": index})
            continue
        reaction_type = clean(reaction.get("reaction_type")).lower()
        if "overall water splitting" in reaction_type:
            excluded.append({"reason": "overall_water_splitting", "reaction_index": index})
            continue
        if "hydrogen evolution" not in reaction_type and reaction_type != "her":
            excluded.append({"reason": "not_her", "reaction_index": index})
            continue
        optimal = reaction.get("optimal_reaction") or {}
        raw = clean(optimal.get("rate")) if isinstance(optimal, dict) else ""
        rate, unit, reason = her_rate(raw)
        if reason:
            excluded.append({"reason": reason, "reaction_index": index})
            continue
        selected_entry = {**entry, "catalytic_performance": [reaction]}
        output = {**row, "step3_entry": selected_entry,
                  "standardized_rate": rate, "performance_label": her_class(rate),
                  "rate_original_unit": unit, "rate_raw": raw,
                  "extraction_view": "same_monomer_best"}
        output["record_id"] = stable_id("same_monomer_best", meta["doi"],
                                        clean(entry["cof_name"]), reaction)
        candidates.append((meta["doi"].lower(), tuple(names), output))
    return candidates, excluded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--task", required=True, choices=("global_best", "same_monomer_best"))
    parser.add_argument("--input", required=True, type=Path, help="Parsed extraction JSONL")
    parser.add_argument("--output", required=True, type=Path, help="Standardized structured JSONL")
    args = parser.parse_args()
    root = root_path(args.root)
    source, output = absolute_path(args.input, root), absolute_path(args.output, root)
    if source == output:
        parser.error("Input and output must differ")
    records, rejections, candidates = [], [], []
    with source.open(encoding="utf-8") as reader:
        for line_number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("row must be an object")
                if args.task == "global_best":
                    records.append(global_record(row))
                else:
                    found, excluded = same_monomer_candidates(row)
                    candidates.extend(found)
                    rejections.extend({"line": line_number, **item} for item in excluded)
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                rejections.append({"line": line_number, "reason": str(error)})
    if args.task == "global_best":
        groups = {}
        for item in records:
            groups.setdefault(item["meta_data"]["doi"].lower(), []).append(item)
        records = []
        for group in groups.values():
            group.sort(key=lambda item: (
                -(item["labels"]["HER_label"]["converted_value_umol_h_g"]
                  if item["labels"]["HER_label"]["converted_value_umol_h_g"] is not None else -1),
                item["record_id"],
            ))
            records.append(group[0])
            selected_rate = group[0]["labels"]["HER_label"]["converted_value_umol_h_g"]
            for item in group[1:]:
                rate = item["labels"]["HER_label"]["converted_value_umol_h_g"]
                rejections.append({"record_id": item["record_id"], "doi": item["meta_data"]["doi"],
                                   "reason": "same_rate_tie_in_paper" if rate == selected_rate else "lower_her_rate_in_paper"})
    if args.task == "same_monomer_best":
        groups = {}
        for doi, monomers, item in candidates:
            groups.setdefault((doi, monomers), []).append(item)
        for group in groups.values():
            group.sort(key=lambda item: (-item["standardized_rate"], item["record_id"]))
            records.append(group[0])
            rejections.extend({"record_id": item["record_id"], "reason": "lower_her_rate_in_monomer_group"}
                              for item in group[1:])
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as writer:
        for row in records:
            writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    rejected = output.with_name(output.stem + "_rejections.jsonl")
    with rejected.open("w", encoding="utf-8") as writer:
        for row in rejections:
            writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} structured records and {len(rejections)} exclusions")


if __name__ == "__main__":
    main()

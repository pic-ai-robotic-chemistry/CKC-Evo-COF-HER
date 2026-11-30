import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from public_prompt_io import absolute_path, root_path

ELECTRODE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*V\s*vs\.?\s*(NHE|SHE|Ag/AgCl|SCE)\s*$", re.I)
BAND_GAP = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*eV\s*$", re.I)


def normalize(row, ag_agcl_offset, sce_offset):
    entry = row.get("step3_entry")
    structure = entry.get("structural_characterization") if isinstance(entry, dict) else None
    if not isinstance(structure, dict):
        raise ValueError("missing structural_characterization")
    monomers = entry.get("monomer") or {}
    named = [m for m in monomers.values() if isinstance(m, dict) and str(m.get("name", "")).strip().lower() not in ("", "-", "n/a")]
    if len(named) < 2:
        raise ValueError("fewer_than_two_named_monomers")
    gap_raw = str(structure.get("band_gap") or "")
    gap = BAND_GAP.fullmatch(gap_raw)
    if not gap:
        raise ValueError("missing_or_unparseable_band_gap")
    parsed = {}
    for field in ("valence_band", "conduction_band"):
        raw = str(structure.get(field) or "")
        match = ELECTRODE.fullmatch(raw)
        if not match:
            raise ValueError("unsupported_or_missing_electrode_reference")
        reference = match.group(2).upper()
        offset = ag_agcl_offset if reference == "AG/AGCL" else sce_offset if reference == "SCE" else 0.0
        parsed[field] = {"raw": raw, "reference": reference,
                         "offset_v": offset, "v_vs_nhe": round(float(match.group(1)) + offset, 4)}
    result = dict(row)
    result["band_edge_normalization"] = {
        "band_gap_raw": gap_raw,
        "band_gap_ev": float(gap.group(1)),
        "valence_band_v_vs_nhe": parsed["valence_band"]["v_vs_nhe"],
        "conduction_band_v_vs_nhe": parsed["conduction_band"]["v_vs_nhe"],
        "valence_band": parsed["valence_band"],
        "conduction_band": parsed["conduction_band"],
        "conversion_rule": "historical_fixed_offsets",
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--unmatched", required=True, type=Path)
    parser.add_argument("--ag-agcl-offset-v", type=float, default=0.197)
    parser.add_argument("--sce-offset-v", type=float, default=0.241)
    args = parser.parse_args()
    root = root_path(args.root)
    source = absolute_path(args.input, root)
    output = absolute_path(args.output, root)
    unmatched = absolute_path(args.unmatched, root)
    if len({source, output, unmatched}) != 3:
        parser.error("Input, output and unmatched paths must differ")
    accepted, skipped = [], []
    with source.open(encoding="utf-8") as reader:
        for line_number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                accepted.append(normalize(row, args.ag_agcl_offset_v, args.sce_offset_v))
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                skipped.append({"line": line_number, "reason": str(error)})
    for path, rows in ((output, accepted), (unmatched, skipped)):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as writer:
            for row in rows:
                writer.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Normalized {len(accepted)} complete-band records; unmatched {len(skipped)}")


if __name__ == "__main__":
    main()

"""Build two-node reasoning queries using a supplied template."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from public_prompt_io import render_reasoning_template, run

VALID_LEVELS = {"\u9ad8", "\u4e2d", "\u4f4e"}

def transform(record, article, *, template):
    labels = record.get("labels", {})
    bg = labels.get("band_gap_label", {}).get("label")
    her = labels.get("HER_label", {}).get("label")
    if bg not in VALID_LEVELS and her not in VALID_LEVELS:
        return None
    monomers = [str(item.get("value", "")).strip() for item in record.get("monomer", {}).values() if isinstance(item, dict)]
    monomers = [item for item in monomers if item and item != "-"]
    parts = [f"Photocatalyst: {record.get('photocatalyst', {}).get('value', 'N/A')}", f"Monomers: {' and '.join(monomers) or 'N/A'}"]
    if bg in VALID_LEVELS:
        parts.append(f"Band Gap Label: {bg}")
    if her in VALID_LEVELS:
        parts.append(f"HER Label: {her}")
    result = dict(record)
    result["query"] = render_reasoning_template(template, {
        "material_info_str": "\n".join(parts),
        "md_content": article,
    })
    return result

if __name__ == "__main__":
    run(transform, "global_best_record.jsonl", requires_template=True)

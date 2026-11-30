"""Parse four historical model-response formats into auditable intermediate JSONL.

Input rows contain the original query metadata and an ``answer`` or ``response``
string. This script does not generate model responses or final training samples.
"""

import argparse
import json
import re
from pathlib import Path

from public_prompt_io import absolute_path, root_path


MULTI_TAGS = (
    "monomer_structure_and_DA", "synthetic_conditions_effect",
    "crystallinity_reason", "morphology_reason", "BET_reason",
    "bandgap_vb_cb_reason", "her_reason", "final_conclusion",
)
TWO_NODE_SOURCE_KEYS = (
    "meta_data", "type", "COF_type", "step1", "step2", "index",
    "photocatalyst", "monomer", "synthesis_condition",
    "structural_characterization", "photocatalytic_hydrogen_evolution", "labels",
)


def tag(text, name):
    match = re.search(rf"<{re.escape(name)}>(.*?)</{re.escape(name)}>", text, re.DOTALL)
    if not match:
        raise ValueError(f"Missing <{name}> response tag")
    return match.group(1).strip()


def response(row):
    value = row.get("answer") or row.get("response")
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing model answer/response text")
    return value


def paper_metadata(row):
    source = row.get("meta_data") or row
    metadata = {key: source.get(key) for key in ("doi", "folder", "file_name") if source.get(key)}
    if not metadata.get("doi"):
        raise ValueError("Missing source DOI")
    return metadata


def parse_row(task, row):
    answer = response(row)
    if task == "global_best":
        # The public prompt places the extraction JSON in <step3>; older
        # response archives used <step2> for that same payload.
        payload_tag = "step3" if re.search(r"<step3>", answer) else "step2"
        objects = json.loads(tag(answer, payload_tag))
        if isinstance(objects, dict):
            objects = [objects]
        if not isinstance(objects, list) or any(not isinstance(item, dict) for item in objects):
            raise ValueError("<step2> must contain a JSON object or object list")
        metadata = paper_metadata(row)
        decisions = {}
        for name in ("step1", "step2"):
            match = re.search(rf"<{name}>(.*?)</{name}>", answer, re.DOTALL)
            if match and match.group(1).strip().lower() in ("yes", "no"):
                decisions[name] = match.group(1).strip().lower()
        return [{**item, **decisions, "meta_data": metadata} for item in objects]
    if task == "same_monomer_best":
        step1 = tag(answer, "step1")
        inventory = json.loads(tag(answer, "step2_inventory"))
        objects = json.loads(tag(answer, "step3"))
        if not isinstance(objects, list) or any(not isinstance(item, dict) for item in objects):
            raise ValueError("<step3> must contain a JSON object list")
        metadata = paper_metadata(row)
        return [{"step1": step1, "step2_inventory": inventory,
                 "step3_entry": item, "meta_data": metadata,
                 "title": row.get("title"), "abstract": row.get("abstract")}
                for item in objects]
    if task == "two_node":
        bg = re.search(r"\[Band\s+Gap\s+Analysis\](.*?)\[Final\s+Conclusion\s*-\s*Band\s+Gap\]", answer, re.DOTALL | re.I)
        her = re.search(r"\[HER\s+Label\s+Explanation\](.*?)\[Final\s+Conclusion\s*-\s*HER\]", answer, re.DOTALL | re.I)
        if not bg or not her:
            raise ValueError("Missing two-node reasoning sections")
        source_classes = {"\u4f4e": "low", "\u4e2d": "medium", "\u9ad8": "high"}
        response_classes = {**source_classes,
                            "\u7f3a\u5931": "unclassified", "\u672a\u5206\u7c7b": "unclassified"}
        raw_bg = tag(answer, "Band_Gap_Label").strip()
        raw_her = tag(answer, "HER_Label").strip()
        bg_label = response_classes.get(raw_bg, raw_bg.lower())
        her_label = response_classes.get(raw_her, raw_her.lower())
        if bg_label not in ("low", "medium", "high", "unclassified") or her_label not in ("low", "medium", "high"):
            raise ValueError("Invalid two-node class label")
        labels = row.get("labels", {})
        expected = labels.get("HER_label", {}).get("label")
        expected_bg = labels.get("band_gap_label", {}).get("label")
        if expected in source_classes and her_label != source_classes[expected]:
            raise ValueError("HER conclusion disagrees with source label")
        if expected_bg in source_classes and bg_label != source_classes[expected_bg]:
            raise ValueError("Band-gap conclusion disagrees with source label")
        return [{"meta_data": paper_metadata(row), "original_data": {key: row[key] for key in TWO_NODE_SOURCE_KEYS if key in row},
                 "Band_Gap_think": bg.group(1).strip(), "HER_think": her.group(1).strip(),
                 "Band_Gap_Label": bg_label, "HER_Label": her_label}]
    if task == "multi_node":
        return [{"meta_data": paper_metadata(row.get("original_data", row)),
                 "original_data": row.get("original_data", row),
                 **{name: tag(answer, name) for name in MULTI_TAGS}}]
    raise ValueError(f"Unsupported task: {task}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True, choices=("global_best", "same_monomer_best", "two_node", "multi_node"))
    parser.add_argument("--root", type=Path, help="Repository root for relative paths; defaults to CKC_EVO_ROOT or script location")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    root = root_path(options.root)
    source, destination = absolute_path(options.input, root), absolute_path(options.output, root)
    if source == destination:
        parser.error("Input and output must differ")
    parsed = []
    with source.open(encoding="utf-8") as reader:
        for number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                parsed.extend(parse_row(options.task, json.loads(line)))
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                parser.error(f"Line {number}: {error}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as writer:
        for item in parsed:
            writer.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"Wrote {len(parsed)} parsed records to {destination}")


if __name__ == "__main__":
    main()

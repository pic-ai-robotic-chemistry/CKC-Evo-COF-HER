import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public_prompt_io import absolute_path, root_path


LABELS = {"\u4f4e": "low", "\u4e2d": "medium", "\u9ad8": "high",
          "low": "low", "medium": "medium", "high": "high"}
STAGES = ("crystallinity", "BET", "HER_performance", "comprehensive_analysis")
FEATURES = ("photocatalyst", "monomer", "synthesis_condition", "structural_characterization")
STRUCTURAL_INPUTS = (
    "color", "BET", "degree_of_crystallinity", "microstructure", "morphology",
    "band_gap", "valence_band", "conduction_band",
)
MULTI_STEPS = (
    ("Monomer structure", "monomer_structure_and_DA"),
    ("Synthesis", "synthetic_conditions_effect"),
    ("Crystallinity", "crystallinity_reason"),
    ("Morphology", "morphology_reason"),
    ("BET", "BET_reason"),
    ("Band gap and band edges", "bandgap_vb_cb_reason"),
    ("HER mechanism", "her_reason"),
    ("Conclusion", "final_conclusion"),
)


def make_candidate(branch, row):
    original = row.get("original_data")
    if not isinstance(original, dict):
        raise ValueError("missing original_data")
    meta = row.get("meta_data") or original.get("meta_data") or {}
    if not meta.get("doi"):
        raise ValueError("missing DOI")
    raw_label = original.get("labels", {}).get("HER_label", {}).get("label")
    answer = LABELS.get(str(raw_label).strip().lower())
    if answer is None:
        raise ValueError("missing three-class HER target")
    if branch == "two_node":
        if row.get("HER_Label") != answer:
            raise ValueError("model HER conclusion disagrees with source target")
        think = "\n\n".join(str(row.get(key, "")).strip() for key in ("Band_Gap_think", "HER_think"))
        qa_type = "HER_performance_classification"
    elif branch == "multi_node":
        think = "\n\n".join(f"{title}: {row.get(key, '').strip()}" for title, key in MULTI_STEPS)
        qa_type = "comprehensive_analysis"
    else:
        raise ValueError(f"unknown reasoning branch: {branch}")
    if not think.strip() or not row.get("HER_think", row.get("her_reason", "")).strip():
        raise ValueError("missing HER reasoning")
    features = {key: original[key] for key in FEATURES if key in original}
    structure = original.get("structural_characterization", {})
    if not isinstance(structure, dict):
        raise ValueError("invalid structural characterization")
    features["structural_characterization"] = {
        key: structure[key] for key in STRUCTURAL_INPUTS if key in structure
    }
    her_data = original.get("photocatalytic_hydrogen_evolution", {})
    if not isinstance(her_data, dict):
        raise ValueError("invalid HER test conditions")
    conditions = {
        key: her_data[key]
        for key in ("cocatalyst", "solvent", "sacrificial_agent", "irradiation_condition")
        if key in her_data
    }
    if conditions:
        features["her_test_conditions"] = conditions
    if not features.get("photocatalyst") or not features.get("monomer"):
        raise ValueError("missing material identity or monomers")
    query = (
        "Given the structured COF material, synthesis and characterization below, "
        "reason about photocatalytic HER and answer with one label: low, medium or high. "
        "The dataset classes are low at or below 5, medium above 5 through 20, "
        "and high above 20 mmol g^-1 h^-1. The measured HER rate and target label "
        "are withheld from this question.\n\n"
        + json.dumps(features, ensure_ascii=False, indent=2)
    )
    canonical = json.dumps(original, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    source_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    sample_id = hashlib.sha256(f"{source_hash}:{branch}:{qa_type}".encode("utf-8")).hexdigest()[:32]
    qc_flags = []
    raw_rate = original.get("labels", {}).get("HER_label", {}).get("parsed_value")
    if raw_rate is not None and re.search(rf"(?<!\d){re.escape(str(raw_rate))}(?!\d)", think):
        qc_flags.append("target_rate_mentioned_in_reasoning")
    return {
        "sample_id": sample_id,
        "qa_type": qa_type,
        "query": query,
        "think": think,
        "answer": answer,
        "meta_data": meta,
        "source_record_id": original.get("record_id"),
        "source_record_sha256": source_hash,
        "reasoning_branch": branch,
        "qc_flags": qc_flags,
        "review_status": "pending_expert_review",
    }


def make_two_node_candidates(row):
    """Link band-gap and HER questions derived from one two-node response."""
    her = make_candidate("two_node", row)
    original = row["original_data"]
    labels = original.get("labels", {})
    gap_label = labels.get("band_gap_label", {}).get("label")
    gap_value = original.get("structural_characterization", {}).get("band_gap", {}).get("value")
    expected_gap = LABELS.get(str(gap_label).strip().lower())
    source_hash = her["source_record_sha256"]
    chain_id = hashlib.sha256(f"{source_hash}:two_node".encode("utf-8")).hexdigest()[:32]
    provenance = row.get("response_provenance")
    if provenance:
        her["response_provenance"] = provenance
    candidates = []
    if expected_gap is not None and str(gap_value or "").strip() not in ("", "-"):
        if row.get("Band_Gap_Label") != expected_gap:
            raise ValueError("model band-gap conclusion disagrees with source target")
        think = str(row.get("Band_Gap_think") or "").strip()
        if not think:
            raise ValueError("missing band-gap reasoning")
        features = {key: original[key] for key in ("photocatalyst", "monomer", "synthesis_condition") if key in original}
        query = (
            "Given the COF material, monomers and synthesis below, reason about its optical band-gap class. "
            "Answer low (<1.6 eV), medium (1.6 through 2.8 eV), or high (>2.8 eV). "
            "The measured gap and target label are withheld.\n\n"
            + json.dumps(features, ensure_ascii=False, indent=2)
        )
        sample_id = hashlib.sha256(f"{source_hash}:two_node:band_gap_classification".encode("utf-8")).hexdigest()[:32]
        flags = []
        raw_gap = labels.get("band_gap_label", {}).get("parsed_value")
        if raw_gap is not None and re.search(rf"(?<!\d){re.escape(str(raw_gap))}(?!\d)", think):
            flags.append("target_gap_mentioned_in_reasoning")
        bg = {
            "sample_id": sample_id,
            "qa_type": "band_gap_classification",
            "query": query,
            "think": think,
            "answer": expected_gap,
            "meta_data": her["meta_data"],
            "source_record_id": her["source_record_id"],
            "source_record_sha256": source_hash,
            "reasoning_branch": "two_node",
            "qc_flags": flags,
            "review_status": "pending_expert_review",
        }
        if provenance:
            bg["response_provenance"] = provenance
        candidates.append(bg)
    candidates.append(her)
    complete = len(candidates) == 2
    for index, candidate in enumerate(candidates):
        candidate["chain_id"] = chain_id
        candidate["stage_index"] = 1 if candidate["qa_type"] == "band_gap_classification" else 2
        candidate["previous_sample_id"] = candidates[index - 1]["sample_id"] if index else None
        candidate["chain_complete"] = complete
        candidate["missing_stages"] = [] if complete else ["band_gap_classification"]
        if not complete:
            candidate["qc_flags"].append("incomplete_two_node_chain")
    return candidates


def make_split_candidate(row):
    """Build one QA candidate from a historical step-3 reasoning segment."""
    task = row.get("task_type")
    if task not in STAGES:
        raise ValueError("unknown split task type")
    original = row.get("original_data")
    if not isinstance(original, dict):
        raise ValueError("missing original_data")
    meta = row.get("meta_data") or original.get("meta_data") or {}
    if not meta.get("doi"):
        raise ValueError("missing DOI")
    think = row.get("reason")
    if not isinstance(think, str) or not think.strip():
        raise ValueError("missing reasoning")
    answer = str(row.get("target") or "").strip()
    if not answer:
        raise ValueError("missing target")
    labels = original.get("labels", {})
    expected = {
        "crystallinity": original.get("structural_characterization", {}).get("degree_of_crystallinity", {}).get("value"),
        "BET": LABELS.get(str(labels.get("BET_label", {}).get("label", "")).strip().lower()),
        "HER_performance": LABELS.get(str(labels.get("HER_label", {}).get("label", "")).strip().lower()),
        "comprehensive_analysis": LABELS.get(str(labels.get("HER_label", {}).get("label", "")).strip().lower()),
    }[task]
    if answer != expected:
        raise ValueError("split target disagrees with structured source")
    stage = STAGES.index(task) + 1
    if row.get("stage_index") != stage:
        raise ValueError("incorrect stage order")
    feature_keys = ("photocatalyst", "monomer", "synthesis_condition")
    if task in ("HER_performance", "comprehensive_analysis"):
        feature_keys += ("structural_characterization",)
    features = {key: original[key] for key in feature_keys if key in original}
    if task in ("HER_performance", "comprehensive_analysis"):
        structure = original.get("structural_characterization", {})
        if not isinstance(structure, dict):
            raise ValueError("invalid structural characterization")
        features["structural_characterization"] = {
            key: structure[key] for key in STRUCTURAL_INPUTS if key in structure
        }
        her_data = original.get("photocatalytic_hydrogen_evolution", {})
        if not isinstance(her_data, dict):
            raise ValueError("invalid HER test conditions")
        conditions = {
            key: her_data[key]
            for key in ("cocatalyst", "solvent", "sacrificial_agent", "irradiation_condition")
            if key in her_data
        }
        if conditions:
            features["her_test_conditions"] = conditions
    if not features.get("photocatalyst") or not features.get("monomer"):
        raise ValueError("missing material identity or monomers")
    question = {
        "crystallinity": "What is the degree of crystallinity of this COF?",
        "BET": "What is the BET surface-area class of this COF: low, medium, or high?",
        "HER_performance": "What is the HER performance class of this COF: low, medium, or high?",
        "comprehensive_analysis": "Considering the full structure-property chain, what is the HER performance class: low, medium, or high?",
    }[task]
    query = question + " Reason step by step. The measured target and its label are withheld.\n\n" + json.dumps(features, ensure_ascii=False, indent=2)
    canonical = json.dumps(original, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    source_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if row.get("source_record_sha256") != source_hash:
        raise ValueError("source record hash mismatch")
    chain_id = hashlib.sha256((source_hash + ":multi_node").encode("utf-8")).hexdigest()[:32]
    if row.get("chain_id") != chain_id:
        raise ValueError("chain id mismatch")
    sample_id = hashlib.sha256(f"{source_hash}:multi_node:{task}".encode("utf-8")).hexdigest()[:32]
    qc_flags = []
    raw_rate = labels.get("HER_label", {}).get("parsed_value")
    if raw_rate is not None and re.search(rf"(?<!\d){re.escape(str(raw_rate))}(?!\d)", think):
        qc_flags.append("target_rate_mentioned_in_reasoning")
    return {
        "sample_id": sample_id,
        "qa_type": task,
        "query": query,
        "think": think,
        "answer": answer,
        "meta_data": meta,
        "source_record_id": original.get("record_id"),
        "source_record_sha256": source_hash,
        "reasoning_branch": "multi_node",
        "chain_id": chain_id,
        "stage_index": stage,
        "previous_sample_id": None,
        "qc_flags": qc_flags,
        "review_status": "pending_expert_review",
    }


def link_split_chains(rows):
    chains = {}
    for row in rows:
        chains.setdefault(row["chain_id"], []).append(row)
    for group in chains.values():
        group.sort(key=lambda row: row["stage_index"])
        stages = [row["stage_index"] for row in group]
        if len(stages) != len(set(stages)):
            raise ValueError("duplicate stage in multi-node chain")
        missing = [task for index, task in enumerate(STAGES, 1) if index not in stages]
        for previous, row in zip([None] + group[:-1], group):
            row["previous_sample_id"] = previous["sample_id"] if previous else None
            row["chain_complete"] = not missing
            row["missing_stages"] = missing
            if missing:
                row["qc_flags"].append("incomplete_multi_node_chain")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Repository root for relative paths")
    parser.add_argument("--two-node", type=Path, help="Parsed two-node reasoning JSONL")
    parser.add_argument("--multi-node", type=Path, help="Parsed multi-node reasoning JSONL")
    parser.add_argument("--multi-node-split", type=Path, help="Step-3 split multi-node JSONL")
    parser.add_argument("--output", required=True, type=Path, help="Private candidate JSONL")
    parser.add_argument("--her-output", type=Path,
                        help="Optional HER-only view of multi-node prediction candidates")
    options = parser.parse_args()
    if options.two_node is None and options.multi_node is None and options.multi_node_split is None:
        parser.error("Provide --two-node, --multi-node and/or --multi-node-split")
    root = root_path(options.root)
    output = absolute_path(options.output, root)
    her_output = absolute_path(options.her_output, root) if options.her_output else None
    inputs = [(branch, absolute_path(path, root)) for branch, path in
              (("two_node", options.two_node), ("multi_node", options.multi_node), ("multi_node_split", options.multi_node_split)) if path is not None]
    if output in (path for _, path in inputs):
        parser.error("Output must differ from input")
    if her_output is not None and (her_output == output or her_output in (path for _, path in inputs)):
        parser.error("HER output must differ from all inputs and the main output")
    candidates = []
    rejections = []
    split_candidates = []
    for branch, path in inputs:
        with path.open(encoding="utf-8") as reader:
            for number, line in enumerate(reader, 1):
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                    if branch == "multi_node_split":
                        split_candidates.append(make_split_candidate(item))
                    elif branch == "two_node":
                        candidates.extend(make_two_node_candidates(item))
                    else:
                        candidates.append(make_candidate(branch, item))
                except (ValueError, TypeError, json.JSONDecodeError) as error:
                    rejections.append({"branch": branch, "source": str(path), "line": number, "reason": str(error)})
    candidates.extend(link_split_chains(split_candidates))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as writer:
        for candidate in candidates:
            writer.write(json.dumps(candidate, ensure_ascii=False) + "\n")
    if her_output is not None:
        her_output.parent.mkdir(parents=True, exist_ok=True)
        with her_output.open("w", encoding="utf-8") as writer:
            for candidate in candidates:
                if candidate["reasoning_branch"] == "multi_node" and candidate["qa_type"] == "HER_performance":
                    writer.write(json.dumps(candidate, ensure_ascii=False) + "\n")
    rejected_path = output.with_name(output.stem + "_rejections.jsonl")
    with rejected_path.open("w", encoding="utf-8") as writer:
        for rejection in rejections:
            writer.write(json.dumps(rejection, ensure_ascii=False) + "\n")
    print(f"Wrote {len(candidates)} training candidates and {len(rejections)} rejections to {output.parent}")


if __name__ == "__main__":
    main()

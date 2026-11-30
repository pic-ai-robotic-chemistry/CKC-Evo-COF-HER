#!/usr/bin/env python3
"""Apply the HER gate, mechanism rules and representative Top-k selection."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from mechanism_tool import RULESET, evaluate_candidate, select_top


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"


def required_features() -> set[str]:
    names: set[str] = set()
    for rule in RULESET["mechanism_gate"]["rules"]:
        predicate = rule["predicate"]
        groups = predicate.get("groups", [predicate.get("conditions", [])])
        for group in groups:
            names.update(item["feature"] for item in group)
    names.update({
        "A_B_compact_reaction_site_match", "A_B_compact_topicity_match",
        "A_B_compact_mean_rigidity_index", "A_B_compact_mean_sp2_fraction",
        "A_B_mean_mol_wt", "A_B_mean_logp", "A_B_mean_tpsa",
        "A_B_mean_rotatable_bonds", "A_B_mean_ring_count",
        "A_B_mean_aromatic_rings", "A_B_mean_heavy_atoms",
        "A_B_compact_mean_hetero_fraction", "overall_iupac_motif_acceptor_btd_count",
        "A_compact_tetratopic", "B_compact_tetratopic",
    })
    for rule in RULESET["ranking"]["family_rules"]:
        for token in rule["required_motifs"]:
            kind, name = token.split(":", 1)
            names.update({f"A_iupac_motif_{kind}_{name}", f"B_iupac_motif_{kind}_{name}"})
    return names


def main() -> None:
    features = pd.read_csv(DATA / "mechanism_features.csv", low_memory=False)
    scores = pd.read_csv(RESULTS / "HER_scores.csv", low_memory=False)
    candidates = pd.read_csv(DATA / "candidate_scope_6494.csv", low_memory=False)
    identities = candidates.loc[
        candidates["latest_scope_status"] == "model_ready_exact_identity"
    ].set_index("candidate_index").to_dict("index")
    for name, frame in (("features", features), ("scores", scores)):
        if frame.empty or frame["candidate_index"].duplicated().any():
            raise ValueError(f"{name} must be nonempty with unique candidate IDs")
    if set(features["candidate_index"]) != set(scores["candidate_index"]) or set(scores["candidate_index"]) != set(identities):
        raise ValueError("Current candidate keys differ between identities, features and scores")

    required = required_features()
    missing = required - set(features.columns)
    if missing:
        raise ValueError(f"Mechanism input is missing: {sorted(missing)}")
    numeric = features.loc[:, sorted(required)].apply(pd.to_numeric, errors="raise")
    if not all(math.isfinite(value) for value in numeric.to_numpy().ravel()):
        raise ValueError("Mechanism inputs must be finite")

    feature_rows = features.set_index("candidate_index").to_dict("index")
    label_field = RULESET["eligibility_gate"]["field"]
    labels = scores.set_index("candidate_index")[label_field].str.lower().to_dict()
    gate_rows, evaluated, evidence_rows = [], [], []
    for candidate in sorted(labels):
        label = labels[candidate]
        eligible = label != "low"
        gate_rows.append({
            "candidate_index": candidate,
            label_field: label,
            "mechanism_eligible": eligible,
            "gate_reason": f"{label_field}=" + ("medium_or_high" if eligible else "low"),
        })
        if not eligible:
            continue
        result = evaluate_candidate(feature_rows[candidate])
        result["candidate_index"] = int(candidate)
        evaluated.append(result)
        evidence_rows.append({
            "candidate_index": candidate,
            label_field: label,
            "retained_by_mechanism_gate": result["retained"],
            "electronic_family": result["electronic_family"],
            "mechanism_support_scores": json.dumps(result["mechanism_support_scores"], ensure_ascii=False),
            "mechanism_filter_status": json.dumps(result["filter_status"], ensure_ascii=False),
            "triggered_gate_rules": json.dumps(result["mechanism_gate_trace"], ensure_ascii=False),
            "ranking_contributions": json.dumps(result["mechanism_ranking_trace"], ensure_ascii=False),
            "multi_mechanism_evidence_score": result["multi_mechanism_evidence_score"],
        })

    selected = select_top(evaluated)
    top_rows = []
    for row in selected:
        identity = identities[row["candidate_index"]]
        top_rows.append({
            "rank": row["final_rank"],
            "candidate_index": row["candidate_index"],
            "candidate_uid": identity["candidate_uid"],
            "new_aldehyde_index": identity["new_aldehyde_index"],
            "new_amine_index": identity["new_amine_index"],
            "monomer_A": identity["monomer_A"],
            "monomer_B": identity["monomer_B"],
            "A_canonical_smiles": identity["A_canonical_smiles"],
            "B_canonical_smiles": identity["B_canonical_smiles"],
            "electronic_family": row["electronic_family"],
            "mechanism_ranking_score": row["multi_mechanism_evidence_score"],
            "repeat_family_penalty": row["repeat_family_penalty"],
            "selection_score": row["selection_score"],
        })

    pd.DataFrame(gate_rows).to_csv(RESULTS / "HER_label_gate.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(evidence_rows).to_csv(RESULTS / "mechanism_evidence_nonlow.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(top_rows).to_csv(RESULTS / "top5_candidates.csv", index=False, encoding="utf-8-sig")
    summary = {
        "model_scored": len(labels),
        "HER_low_excluded": sum(value == "low" for value in labels.values()),
        "mechanism_evaluated": len(evaluated),
        "mechanism_retained": sum(bool(row["retained"]) for row in evaluated),
        "active_mechanism_gate_rules": len(RULESET["mechanism_gate"]["rules"]),
        "active_continuous_ranking_terms": sum(abs(float(value)) > 1e-12 for value in RULESET["ranking"]["feature_weights"].values()),
        "electronic_pair_rules": len(RULESET["ranking"]["family_rules"]),
        "top5_current_candidate_indices": [int(row["candidate_index"]) for row in top_rows],
        "selection_formula": RULESET["selection"]["selection_score"],
    }
    (RESULTS / "03_toolchain_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

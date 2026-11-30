#!/usr/bin/env python3
"""Validate screening outputs and optionally compare with Figure 3."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from mechanism_tool import RULESET, evaluate_candidate, select_top


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
STRUCTURE_PAIR = ["A_canonical_smiles", "B_canonical_smiles"]


def read_unique(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, keep_default_na=False, float_precision="round_trip").set_index(
        "candidate_index", verify_integrity=True
    )


def recompute_evidence(ready: pd.DataFrame, evidence: pd.DataFrame) -> list[dict]:
    # Use the same CSV numeric parsing as the production evaluator.
    features = pd.read_csv(ROOT / "data/mechanism_features.csv", low_memory=False).set_index(
        "candidate_index", verify_integrity=True
    )
    if set(features.index) != set(ready.index):
        raise AssertionError("Mechanism features must cover the model-ready candidates")

    trace_fields = {
        "mechanism_support_scores": "mechanism_support_scores",
        "mechanism_filter_status": "filter_status",
        "triggered_gate_rules": "mechanism_gate_trace",
        "ranking_contributions": "mechanism_ranking_trace",
    }
    recomputed = []
    for candidate, values in features.loc[evidence.index].to_dict("index").items():
        run = evaluate_candidate(values)
        saved = evidence.loc[candidate]
        for column, key in trace_fields.items():
            if json.loads(saved[column]) != run[key]:
                raise AssertionError(f"Recomputed {column} differs for candidate {candidate}")
        if saved["retained_by_mechanism_gate"] != run["retained"]:
            raise AssertionError(f"Recomputed gate decision differs for candidate {candidate}")
        if saved["electronic_family"] != run["electronic_family"]:
            raise AssertionError(f"Recomputed electronic family differs for candidate {candidate}")
        if not math.isclose(
            saved["multi_mechanism_evidence_score"], run["multi_mechanism_evidence_score"],
            rel_tol=0.0, abs_tol=1e-12,
        ):
            raise AssertionError(f"Recomputed ranking score differs for candidate {candidate}")
        run["candidate_index"] = int(candidate)
        recomputed.append(run)
    return recomputed


def check_reference(top: pd.DataFrame) -> dict:
    reference = pd.read_csv(ROOT / "data/figure3_reference_candidates.csv", keep_default_na=False)
    count = int(RULESET["selection"]["top_k"])
    if len(reference) != count or reference["candidate_uid"].duplicated().any() or (
        reference[STRUCTURE_PAIR].eq("").any().any() or reference.duplicated(STRUCTURE_PAIR).any()
    ):
        raise AssertionError("Figure 3 reference must contain distinct, nonempty chemical identities")
    if sorted(reference["measured_HER_rank"]) != list(range(1, count + 1)):
        raise AssertionError("Figure 3 reference must contain consecutive measured HER ranks")
    fields = ["candidate_uid", *STRUCTURE_PAIR]
    computed = top[fields].set_index("candidate_uid", verify_integrity=True).to_dict("index")
    expected = reference[fields].set_index("candidate_uid").to_dict("index")
    mismatched_uids = sorted(uid for uid in computed.keys() & expected.keys() if computed[uid] != expected[uid])
    selected_only = sorted(computed.keys() - expected.keys())
    reference_only = sorted(expected.keys() - computed.keys())
    matches = not (mismatched_uids or selected_only or reference_only)
    selection_order = top["candidate_uid"].tolist()
    measured_order = reference.sort_values("measured_HER_rank")["candidate_uid"].tolist()
    return {
        "status": "pass" if matches else "identity_mismatch",
        "figure3_reference_identity_set_matches": matches,
        "selection_order_matches_measured_HER_order": matches and selection_order == measured_order,
        "selection_order": selection_order,
        "figure3_measured_HER_order": measured_order,
        "selected_only_uids": selected_only,
        "reference_only_uids": reference_only,
        "structure_mismatch_uids": mismatched_uids,
    }


def write_report(filename: str, report: dict) -> None:
    text = json.dumps(report, ensure_ascii=False, indent=2)
    (RESULTS / filename).write_text(text + "\n", encoding="utf-8")
    print(text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-figure3", action="store_true",
        help="After standard validation, compare selected identities against the frozen Figure 3 reference.",
    )
    args = parser.parse_args()

    cohort = read_unique(ROOT / "data/candidate_scope_6494.csv")
    ready = cohort.loc[cohort["latest_scope_status"] == "model_ready_exact_identity"]
    scores = read_unique(RESULTS / "HER_scores.csv")
    gate = read_unique(RESULTS / "HER_label_gate.csv")
    evidence = read_unique(RESULTS / "mechanism_evidence_nonlow.csv")
    top = read_unique(RESULTS / "top5_candidates.csv").sort_values("rank")
    if set(scores.index) != set(ready.index) or set(gate.index) != set(ready.index):
        raise AssertionError("HER scores and gate must cover the same model-ready candidates")

    mapping = json.loads((ROOT / "model/label_mapping.json").read_text(encoding="utf-8"))
    labels = [mapping[key] for key in sorted(mapping, key=int)]
    probabilities = scores[[f"P_HER_{label}" for label in labels]].to_numpy()
    if not np.isfinite(probabilities).all() or ((probabilities < 0) | (probabilities > 1)).any():
        raise AssertionError("HER probabilities fall outside [0, 1]")
    if not np.allclose(probabilities.sum(axis=1), 1.0, rtol=0.0, atol=2e-6):
        raise AssertionError("HER class probabilities must sum to one")
    expected_labels = np.asarray(labels)[probabilities.argmax(axis=1)]
    label_field = RULESET["eligibility_gate"]["field"]
    if not np.array_equal(scores[label_field], expected_labels):
        raise AssertionError("HER labels disagree with the maximum-probability class")

    nonlow = scores[label_field].ne(RULESET["eligibility_gate"]["value"])
    if not gate.loc[scores.index, label_field].eq(scores[label_field]).all():
        raise AssertionError("Gate labels disagree with HER output")
    if not gate.loc[scores.index, "mechanism_eligible"].eq(nonlow).all():
        raise AssertionError("Gate status disagrees with HER labels")
    if set(evidence.index) != set(scores.index[nonlow]):
        raise AssertionError("Mechanism evidence must contain exactly the non-low candidates")
    if not evidence[label_field].eq(scores.loc[evidence.index, label_field]).all():
        raise AssertionError("Mechanism evidence labels disagree with HER output")

    rules = RULESET["mechanism_gate"]["rules"]
    registry = pd.read_csv(ROOT / "docs/active_rule_registry.csv")
    if len(registry) != len(rules) or set(registry["rule_id"]) != {rule["rule_id"] for rule in rules}:
        raise AssertionError("Active rule registry disagrees with executable rules")

    recomputed = recompute_evidence(ready, evidence)
    selected = select_top(recomputed)
    if top.index.tolist() != [row["candidate_index"] for row in selected]:
        raise AssertionError("Published selection disagrees with the recomputed mechanism evidence")
    identity_fields = [
        "candidate_uid", "new_aldehyde_index", "new_amine_index", "monomer_A", "monomer_B",
        *STRUCTURE_PAIR,
    ]
    if not top[identity_fields].equals(ready.loc[top.index, identity_fields]):
        raise AssertionError("Selected identities disagree with the candidate table")
    for (_, actual), row in zip(top.iterrows(), selected, strict=True):
        if actual["rank"] != row["final_rank"] or actual["electronic_family"] != row["electronic_family"]:
            raise AssertionError("Selected rank or family disagrees with the mechanism evidence")
        for field, key in (
            ("mechanism_ranking_score", "multi_mechanism_evidence_score"),
            ("repeat_family_penalty", "repeat_family_penalty"),
            ("selection_score", "selection_score"),
        ):
            if not math.isclose(actual[field], row[key], rel_tol=0.0, abs_tol=1e-12):
                raise AssertionError(f"Selected score disagrees with the mechanism evidence: {field}")

    structure_sizes = ready.groupby(STRUCTURE_PAIR).size()
    collisions = structure_sizes[structure_sizes.gt(1)]
    if ready[STRUCTURE_PAIR].eq("").any().any() or not collisions.empty:
        raise AssertionError("The model-ready cohort contains unverified or duplicate structure pairs")
    report = {
        "status": "pass",
        "monomer_index_order": "Figure 2 axis (plot_coordinate_zero_based)",
        "candidate_count": len(cohort),
        "model_ready_structure_identity_audit": {
            "unique_stored_canonical_smiles_pairs": len(structure_sizes),
            "duplicate_stored_structure_groups": len(collisions),
            "rows_in_duplicate_groups": int(collisions.sum()),
        },
        "HER_label_counts": scores[label_field].value_counts().to_dict(),
        "mechanism_evaluated": len(evidence),
        "mechanism_retained": int(evidence["retained_by_mechanism_gate"].sum()),
        "active_rule_count": len(rules),
        "selected_count": len(top),
        "mechanism_recomputed_from_feature_matrix": len(recomputed),
        "selection_verified_against_recomputed_evidence": True,
    }
    write_report("VALIDATION_REPORT.json", report)

    if args.check_figure3:
        comparison = check_reference(top)
        write_report("FIGURE3_COMPARISON.json", comparison)
        if not comparison["figure3_reference_identity_set_matches"]:
            raise SystemExit("Computed shortlist does not match the frozen Figure 3 candidate identities")


if __name__ == "__main__":
    main()

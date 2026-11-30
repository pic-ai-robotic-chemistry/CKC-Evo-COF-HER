#!/usr/bin/env python3
"""Validate the current deduplicated monomer and candidate inputs."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"


def main() -> None:
    monomers = pd.read_csv(DATA / "monomer_library.csv", keep_default_na=False)
    candidates = pd.read_csv(DATA / "candidate_scope_6494.csv", keep_default_na=False)
    scope_decisions = pd.read_csv(DATA / "monomer_scope_decisions.csv", keep_default_na=False)
    her_input = pd.read_csv(DATA / "HER_model_input.csv", low_memory=False)
    mechanism = pd.read_csv(DATA / "mechanism_features.csv", low_memory=False)
    feature_names = pd.read_csv(ROOT / "model/feature_names.csv")["feature_name"].tolist()

    if monomers.duplicated(["role", "new_index"]).any():
        raise ValueError("Duplicate role/new_index in the monomer library")
    expected_indices = {"aldehyde": set(range(124)), "amine": set(range(125))}
    observed_indices = {
        role: set(group["new_index"].astype(int))
        for role, group in monomers.groupby("role")
    }
    if observed_indices != expected_indices:
        raise ValueError("Monomer indices must be zero-based: aldehyde 0..123 and amine 0..124")
    usable = monomers["structure_usable"].eq(True)
    if not usable.eq(monomers["canonical_smiles"].ne("")).all():
        raise ValueError("Monomer structure usability and canonical SMILES must agree")
    if monomers.loc[usable].duplicated(["role", "canonical_smiles"]).any():
        raise ValueError("Duplicate verified canonical SMILES within a monomer role")

    prefixes = {"aldehyde": "Ald", "amine": "Ami"}
    axis = monomers.set_index(["role", "new_index"]).to_dict("index")
    for (role, index), row in axis.items():
        if row["entity_id"] != f"{prefixes[role]}-{index}":
            raise ValueError(f"Monomer ID disagrees with Figure 2 axis: {role}/{index}")

    if len(candidates) != 6494 or candidates["candidate_index"].duplicated().any():
        raise ValueError("Expected 6,494 unique current candidate pairs")
    calculated = candidates["new_aldehyde_index"].astype(int) * 125 + candidates["new_amine_index"].astype(int)
    if not calculated.eq(candidates["candidate_index"].astype(int)).all():
        raise ValueError("Current candidate_index must equal aldehyde_index * 125 + amine_index")
    for row in candidates.itertuples(index=False):
        a = axis.get(("aldehyde", row.new_aldehyde_index))
        b = axis.get(("amine", row.new_amine_index))
        uid = f"A{row.new_aldehyde_index:03d}_B{row.new_amine_index:03d}"
        if row.candidate_uid != uid or not a or not b or (
            row.A_canonical_smiles, row.B_canonical_smiles
        ) != (a["canonical_smiles"], b["canonical_smiles"]):
            raise ValueError(f"Candidate does not match Figure 2 monomer identities: {row.candidate_index}")

    excluded_amines = set()
    for row in scope_decisions.itertuples(index=False):
        entry = axis.get(("amine", row.new_index))
        if row.role != "amine" or not entry or (
            row.entity_id, row.scope_status
        ) != (entry["entity_id"], "out_of_scope_nitrile_only"):
            raise ValueError(f"Scope decision does not match a Figure 2 monomer: {row.entity_id}")
        excluded_amines.add(row.new_index)
    if not candidates["new_amine_index"].isin(excluded_amines).eq(
        candidates["latest_scope_status"].eq("out_of_scope_nitrile_only")
    ).all():
        raise ValueError("Candidate scope flags do not match the Figure 2 monomer exclusions")

    expected_status = {
        "model_ready_exact_identity",
        "identity_or_feature_pending",
        "out_of_scope_nitrile_only",
    }
    status_counts = candidates["latest_scope_status"].value_counts().to_dict()
    if set(status_counts) != expected_status:
        raise ValueError(f"Unexpected current candidate statuses: {status_counts}")
    assigned_ready = candidates["latest_scope_status"].eq("model_ready_exact_identity")
    verified = candidates[["A_canonical_smiles", "B_canonical_smiles"]].ne("").all(axis=1)
    if not candidates["both_structures_verified"].eq(verified).all():
        raise ValueError("Candidate structure verification flags disagree with the paired structures")
    if not candidates["model_input_available"].eq(assigned_ready).all():
        raise ValueError("Model availability flags disagree with candidate scope")
    if (assigned_ready & ~verified).any():
        raise ValueError("Model-ready cohort includes unverified chemical identities")

    if her_input["candidate_index"].duplicated().any():
        raise ValueError("Duplicate candidate key in HER model input")
    if list(her_input.columns) != ["candidate_index", *feature_names]:
        raise ValueError("HER model input does not match the frozen 331-feature schema")
    if mechanism["candidate_index"].duplicated().any():
        raise ValueError("Duplicate candidate key in mechanism features")

    ready = candidates.loc[assigned_ready]
    if ready.empty or ready.duplicated(["A_canonical_smiles", "B_canonical_smiles"]).any():
        raise ValueError("Model-ready cohort must be nonempty with unique canonical SMILES pairs")
    ready_ids = set(ready["candidate_index"].astype(int))
    if ready_ids != set(her_input["candidate_index"].astype(int)) or ready_ids != set(mechanism["candidate_index"].astype(int)):
        raise ValueError("Current identity, HER input and mechanism input candidate keys differ")

    RESULTS.mkdir(parents=True, exist_ok=True)
    ready.to_csv(RESULTS / "model_ready_candidates.csv", index=False, encoding="utf-8-sig")
    candidates.loc[candidates["latest_scope_status"] == "identity_or_feature_pending"].to_csv(
        RESULTS / "identity_or_feature_pending.csv", index=False, encoding="utf-8-sig"
    )
    candidates.loc[candidates["latest_scope_status"] == "out_of_scope_nitrile_only"].to_csv(
        RESULTS / "out_of_imine_scope_nitrile_only_143.csv", index=False, encoding="utf-8-sig"
    )
    summary = {
        "monomer_index_base": 0,
        "monomer_index_order": "Figure 2 deduplicated axis (plot_coordinate_zero_based)",
        "candidate_id_formula": "new_aldehyde_index * 125 + new_amine_index",
        "monomer_counts": {"aldehyde": 124, "amine": 125},
        "current_candidate_pairs": len(candidates),
        "candidate_status_counts": status_counts,
        "HER_model_input_rows": len(her_input),
        "mechanism_input_rows": len(mechanism),
    }
    (RESULTS / "01_input_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

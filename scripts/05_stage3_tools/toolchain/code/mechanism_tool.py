#!/usr/bin/env python3
"""Standalone evaluator for the complete V24 rule release."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


DATA = Path(__file__).resolve().parent.parent / "data"
RULESET = json.loads((DATA / "rules.json").read_text(encoding="utf-8"))


def number(row: dict[str, Any], key: str) -> float:
    if key not in row or row[key] is None or str(row[key]).strip() == "":
        raise ValueError(f"Missing required structure feature: {key}")
    try:
        value = float(row[key])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Non-numeric structure feature: {key}") from exc
    if not math.isfinite(value):
        raise ValueError(f"Non-finite structure feature: {key}")
    return value


def condition(row: dict[str, Any], item: dict[str, Any]) -> bool:
    key = item["feature"]
    if key not in row or row[key] is None or str(row[key]).strip() == "":
        raise ValueError(f"Missing rule input: {key}")
    value, op, target = row[key], item["op"], item["value"]
    if op == "in":
        return str(value).lower() in {str(v).lower() for v in target}
    value = number(row, key)
    if op == "between":
        return float(target[0]) <= value <= float(target[1])
    if op == ">":
        return value > float(target)
    if op == ">=":
        return value >= float(target)
    if op == "<":
        return value < float(target)
    if op == "<=":
        return value <= float(target)
    if op == "==":
        return value == float(target)
    raise ValueError(f"Unsupported rule operator: {op}")


def matches(row: dict[str, Any], predicate: dict[str, Any]) -> bool:
    mode = predicate.get("mode", "all")
    if mode == "any_groups":
        return any(
            all(condition(row, item) for item in group)
            for group in predicate.get("groups", [])
        )
    checks = [condition(row, item) for item in predicate.get("conditions", [])]
    if mode == "all":
        return all(checks)
    if mode == "any":
        return any(checks)
    raise ValueError(f"Unsupported predicate mode: {mode}")


def motif(row: dict[str, Any], kind: str, name: str) -> bool:
    return max(
        number(row, f"A_iupac_motif_{kind}_{name}"),
        number(row, f"B_iupac_motif_{kind}_{name}"),
    ) > 0


def electronic_family(row: dict[str, Any]) -> str:
    for item in RULESET["ranking"]["family_rules"]:
        if all(motif(row, *token.split(":", 1)) for token in item["required_motifs"]):
            return item["family"]
    return "other"


def feature_values(row: dict[str, Any]) -> dict[str, float]:
    values = {
        "reaction_site_match": number(row, "A_B_compact_reaction_site_match"),
        "topicity_match": number(row, "A_B_compact_topicity_match"),
        "rigidity": number(row, "A_B_compact_mean_rigidity_index"),
        "sp2_fraction": number(row, "A_B_compact_mean_sp2_fraction"),
        "mean_molecular_weight": number(row, "A_B_mean_mol_wt"),
        "mean_logp": number(row, "A_B_mean_logp"),
        "mean_tpsa": number(row, "A_B_mean_tpsa"),
        "mean_rotatable_bonds": number(row, "A_B_mean_rotatable_bonds"),
        "mean_ring_count": number(row, "A_B_mean_ring_count"),
        "mean_aromatic_ring_count": number(row, "A_B_mean_aromatic_rings"),
        "mean_heavy_atom_count": number(row, "A_B_mean_heavy_atoms"),
        "mean_hetero_fraction": number(row, "A_B_compact_mean_hetero_fraction"),
        "btd_count": number(row, "overall_iupac_motif_acceptor_btd_count"),
        "both_tetratopic": min(
            number(row, "A_compact_tetratopic"), number(row, "B_compact_tetratopic")
        ),
    }
    for feature, center in RULESET["ranking"]["balance_centers"].items():
        values[f"{feature}_balance"] = -abs(values[feature] - float(center))
    return values


def compare(value: float, spec: dict[str, Any]) -> bool | None:
    op, target = spec["operator"], spec["value"]
    if op == "not_evaluable":
        return None
    if op == ">":
        return value > float(target)
    if op == ">=":
        return value >= float(target)
    raise ValueError(f"Unsupported pass operator: {op}")


def evaluate_candidate(row: dict[str, Any]) -> dict[str, Any]:
    gate = RULESET["mechanism_gate"]
    raw = {mechanism: 0.0 for mechanism in gate["scale_95pct"]}
    gate_trace = {mechanism: [] for mechanism in raw}
    for rule in gate["rules"]:
        if matches(row, rule["predicate"]):
            mechanism = rule["mechanism_category"]
            raw[mechanism] += float(rule["weight"])
            gate_trace[mechanism].append(rule["rule_id"])

    support = {}
    for mechanism, value in raw.items():
        scale = float(gate["scale_95pct"][mechanism])
        support[mechanism] = max(-1.0, min(1.0, value / scale)) if scale > 0 else 0.0

    status = {}
    for mechanism, spec in gate["pass_conditions"].items():
        result = compare(support.get(mechanism, 0.0), spec)
        status[mechanism] = "not_evaluable" if result is None else "pass" if result else "fail"
    retained = all(value != "fail" for value in status.values())

    values = feature_values(row)
    contributions = {
        feature: values[feature] * float(weight)
        for feature, weight in RULESET["ranking"]["feature_weights"].items()
    }
    ranking_scores = {
        mechanism: sum(contributions.get(feature, 0.0) for feature in features)
        for mechanism, features in RULESET["ranking"]["mechanism_features"].items()
    }
    ranking_trace = {
        mechanism: [
            {"feature": feature, "contribution": contributions.get(feature, 0.0)}
            for feature in features
            if abs(contributions.get(feature, 0.0)) > 1e-12
        ]
        for mechanism, features in RULESET["ranking"]["mechanism_features"].items()
    }

    family = electronic_family(row)
    family_spec = next(
        (item for item in RULESET["ranking"]["family_rules"] if item["family"] == family),
        None,
    )
    bonus = (
        float(family_spec["bonus"])
        if family_spec is not None
        else float(RULESET["ranking"]["other_family_bonus"])
    ) * float(RULESET["ranking"]["bonus_scale"])
    if bonus:
        light = bonus * float(RULESET["ranking"]["pair_bonus_partition"]["Light Harvesting"])
        charge = bonus * float(
            RULESET["ranking"]["pair_bonus_partition"]["Charge Transport & Separation"]
        )
        ranking_scores["Light Harvesting"] += light
        ranking_scores["Charge Transport & Separation"] += charge
        ranking_trace["Light Harvesting"].append(
            {"feature": f"pair_rule:{family}", "contribution": light}
        )
        ranking_trace["Charge Transport & Separation"].append(
            {"feature": f"pair_rule:{family}", "contribution": charge}
        )

    return {
        "electronic_family": family,
        "mechanism_raw_rule_sums": raw,
        "mechanism_support_scores": support,
        "mechanism_gate_trace": gate_trace,
        "filter_status": status,
        "retained": retained,
        "mechanism_scores": ranking_scores,
        "mechanism_ranking_trace": ranking_trace,
        "multi_mechanism_evidence_score": sum(ranking_scores.values()),
    }


def select_top(candidates: list[dict[str, Any]], k: int | None = None) -> list[dict[str, Any]]:
    if k is None:
        k = int(RULESET["selection"]["top_k"])
    remaining = [dict(item) for item in candidates if item.get("retained", False)]
    selected: list[dict[str, Any]] = []
    family_counts: dict[str, int] = {}
    penalty_scale = float(RULESET["selection"]["repeat_family_penalty"])
    for final_rank in range(1, min(k, len(remaining)) + 1):
        for item in remaining:
            family = str(item["electronic_family"])
            penalty = penalty_scale * family_counts.get(family, 0)
            item["repeat_family_penalty"] = penalty
            item["selection_score"] = float(item["multi_mechanism_evidence_score"]) - penalty
        remaining.sort(key=lambda item: (-item["selection_score"], int(item["candidate_index"])))
        chosen = remaining.pop(0)
        chosen["final_rank"] = final_rank
        selected.append(chosen)
        family = str(chosen["electronic_family"])
        family_counts[family] = family_counts.get(family, 0) + 1
    return selected

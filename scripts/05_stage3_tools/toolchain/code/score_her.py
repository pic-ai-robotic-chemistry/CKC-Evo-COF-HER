#!/usr/bin/env python3
"""Apply the frozen three-class HER evidence model to current candidates."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
MODEL = ROOT / "model"
RESULTS = ROOT / "results"
LABEL_FIELD = "HER_ML_gate"


def main() -> None:
    frame = pd.read_csv(DATA / "HER_model_input.csv", low_memory=False)
    names = pd.read_csv(MODEL / "feature_names.csv")["feature_name"].tolist()
    mapping = json.loads((MODEL / "label_mapping.json").read_text(encoding="utf-8"))
    if frame.empty or frame["candidate_index"].duplicated().any():
        raise ValueError("HER model inputs must be nonempty with unique candidate keys")
    if list(frame.columns) != ["candidate_index", *names]:
        raise ValueError("HER input schema or feature order differs from the frozen model")
    x = frame.loc[:, names].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(x.to_numpy()).all():
        raise ValueError("HER model input must be finite")

    model = joblib.load(MODEL / "HER_structure_property_OOF_XGBoost.joblib")
    probability = model.predict_proba(x.to_numpy())
    classes = [mapping[str(value)] for value in model.classes_]
    positions = {name: i for i, name in enumerate(classes)}
    if set(positions) != {"high", "low", "medium"}:
        raise ValueError(f"Unexpected HER classes: {classes}")
    predicted = np.asarray(classes)[np.argmax(probability, axis=1)]
    output = pd.DataFrame({
        "candidate_index": frame["candidate_index"].astype(int),
        LABEL_FIELD: predicted,
        "P_HER_high": probability[:, positions["high"]],
        "P_HER_low": probability[:, positions["low"]],
        "P_HER_medium": probability[:, positions["medium"]],
    })
    output.to_csv(RESULTS / "HER_scores.csv", index=False, encoding="utf-8-sig")
    summary = {
        "input_rows": len(frame),
        "feature_count": len(names),
        "label_field": LABEL_FIELD,
        "label_source": "Frozen three-class XGBoost HER classifier",
        "label_counts": output[LABEL_FIELD].value_counts().to_dict(),
        "label_rule": "argmax(P_HER_high, P_HER_low, P_HER_medium)",
        "model_retrained": False,
    }
    (RESULTS / "02_HER_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

"""Recompute HER prediction metrics from ID-aligned gold/prediction rows.

Invalid predictions remain in every metric's support and the accuracy
denominator. Non-HER tasks cannot enter the evaluation.
"""

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public_prompt_io import absolute_path, root_path

BENCHMARKS = {
    "literature_90": ("her_literature_90_gold.jsonl", "HER_performance_classification",
                      {"low": 30, "medium": 30, "high": 30}),
    "wet_lab_18": ("her_wet_lab_18_gold.jsonl", "wet_lab_HER_performance_classification",
                   {"low": 8, "medium": 5, "high": 5}),
}

TASK_LABELS = {
    "HER_performance_classification": ("low", "medium", "high"),
    "wet_lab_HER_performance_classification": ("low", "medium", "high"),
    "HER_performance": ("low", "medium", "high"),
}
ALIASES = {"高": "high", "中": "medium", "低": "low"}
TAG = re.compile(r"<(?:final_conclusion|HER_Label)>\s*(.*?)\s*</(?:final_conclusion|HER_Label)>", re.I | re.S)
BOLD = re.compile(r"\*\*\s*(high|medium|low)\s*\*\*", re.I)
HER_CONTEXT = re.compile(r"photocatalyt|hydrogen evolution|\bher\b|performance|classif|categor|falls|exhibits", re.I)


def rows(path):
    with path.open(encoding="utf-8-sig") as reader:
        first = reader.read(1)
        while first and first.isspace():
            first = reader.read(1)
        reader.seek(0)
        if first == "[":
            for number, row in enumerate(json.load(reader), 1):
                yield number, row
        else:
            for number, line in enumerate(reader, 1):
                if line.strip():
                    yield number, json.loads(line)


def label(value, labels):
    if value is None:
        return None
    text = str(value).strip()
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1].strip()
    elif "<think>" in text:
        return None
    if "<unused7>" in text:
        text = text.rsplit("<unused7>", 1)[1].removesuffix("<end>").strip()
    tags = TAG.findall(text)
    if len(tags) > 1:
        return None
    if tags:
        text = tags[0].strip()
    text = text.strip("[] \t\r\n\"'.").lower()
    text = ALIASES.get(text, text)
    if text in labels:
        return text
    if tags:
        return None
    bold = BOLD.search(text)
    if bold and bold.start() <= 260 and not re.search(r"threshold|cutoff|label definitions", text[:bold.start()], re.I):
        context = text[max(0, bold.start() - 100):bold.end() + 100]
        if HER_CONTEXT.search(context):
            return bold.group(1).lower()
    return None


def metric(group, labels):
    n = len(group)
    valid = [row for row in group if row["prediction"] is not None]
    correct = sum(row["gold"] == row["prediction"] for row in group)
    per_class = []
    matrix = Counter((row["gold"], row["prediction"] or "invalid") for row in group)
    for name in labels:
        tp = matrix[name, name]
        support = sum(row["gold"] == name for row in group)
        predicted = sum(row["prediction"] == name for row in group)
        precision = tp / predicted if predicted else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class.append({"label": name, "support": support, "precision": precision,
                          "recall": recall, "f1": f1})
    present = [item["recall"] for item in per_class if item["support"]]
    return ({"n": n, "valid_predictions": len(valid), "invalid_predictions": n - len(valid),
             "accuracy": correct / n, "macro_f1": sum(item["f1"] for item in per_class) / len(labels),
             "balanced_accuracy": sum(present) / len(present) if present else 0.0},
            per_class, matrix)


def write_csv(path, fields, records):
    with path.open("w", encoding="utf-8", newline="") as writer_file:
        writer = csv.DictWriter(writer_file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--predictions", "--input", dest="input", required=True, type=Path, help="Model responses with sample_id")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--dataset", default="literature_90", choices=BENCHMARKS)
    parser.add_argument("--model", help="Model identifier when absent from input rows")
    parser.add_argument("--expected-count", type=int, help="Require this many accepted rows per model group and zero rejected rows")
    args = parser.parse_args()
    root = root_path(args.root)
    source, out = absolute_path(args.input, root), absolute_path(args.output_dir, root)
    if out == source or source in out.parents:
        parser.error("Output directory must not contain or replace the input file")
    if args.expected_count is not None and args.expected_count < 1:
        parser.error("--expected-count must be positive")
    grouped, rejected, seen, per_sample = defaultdict(list), [], set(), []
    try:
        gold_file, official_task, expected_labels = BENCHMARKS[args.dataset]
        expected_count = sum(expected_labels.values())
        if args.expected_count not in (None, expected_count):
            parser.error(f"{args.dataset} requires all {expected_count} sample IDs for each model")
        args.expected_count = expected_count
        gold_rows = list(rows(root / "data/test" / gold_file))
        answer_key = {row["sample_id"]: row["target"] for _, row in gold_rows}
        if (len(gold_rows) != expected_count or len(answer_key) != expected_count or
                Counter(answer_key.values()) != expected_labels):
            parser.error(f"Invalid {args.dataset} answer key")
        for number, row in rows(source):
            try:
                if not isinstance(row, dict):
                    raise ValueError("row must be an object")
                sample_id = str(row.get("sample_id") or "").strip()
                if sample_id not in answer_key:
                    raise ValueError(f"sample_id does not belong to {args.dataset}")
                if any(field in row for field in ("target", "true_label", "gold")):
                    raise ValueError("Submit model predictions without gold labels")
                if row.get("qa_type", official_task) != official_task:
                    raise ValueError(f"Unexpected task for {args.dataset}")
                if not any(field in row for field in ("response", "answer", "predict", "predicted_answer")):
                    raise ValueError("Missing model response field")
                if args.model and row.get("model", args.model) != args.model:
                    raise ValueError("Model ID differs from --model")
                row = {**row, "target": answer_key[sample_id], "qa_type": official_task}
                model = str(row.get("model") or args.model or "").strip()
                task = row.get("qa_type")
                labels = TASK_LABELS.get(task)
                if not sample_id or not model or not labels:
                    raise ValueError("missing sample_id, model or supported qa_type")
                key = (args.dataset, task, model, sample_id)
                if key in seen:
                    raise ValueError("duplicate sample_id within dataset/task/model")
                seen.add(key)
                gold = label(row.get("target", row.get("true_label")), labels)
                if gold is None:
                    raise ValueError("missing or invalid gold label")
                raw_prediction = next((row[name] for name in ("response", "answer", "predict", "predicted_answer")
                                       if row.get(name) is not None), None)
                prediction = label(raw_prediction, labels)
                grouped[args.dataset, task, model].append({"sample_id": sample_id, "gold": gold,
                                                           "prediction": prediction})
                per_sample.append({"dataset": args.dataset, "qa_type": task, "model": model,
                                   "sample_id": sample_id, "source_id": row.get("source_id"),
                                   "source_index": row.get("source_index"), "source_doi": row.get("source_doi"),
                                   "gold": gold, "prediction": prediction, "prediction_raw": raw_prediction,
                                   "correct": prediction == gold})
            except ValueError as error:
                rejected.append({"line": number, "reason": str(error)})
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    if not grouped:
        parser.error("No evaluable rows")
    if args.expected_count is not None:
        if rejected:
            parser.error(f"Strict evaluation has {len(rejected)} rejected rows")
        for key, group in grouped.items():
            if len(group) != args.expected_count:
                parser.error(f"Expected {args.expected_count} rows for {key}; found {len(group)}")
    aligned_gold = {}
    for (dataset, task, _model), group in grouped.items():
        cohort = (dataset, task)
        id_to_gold = {row["sample_id"]: row["gold"] for row in group}
        if cohort in aligned_gold and aligned_gold[cohort] != id_to_gold:
            parser.error(f"Models in {cohort} have different sample IDs or gold labels")
        aligned_gold[cohort] = id_to_gold
    out.mkdir(parents=True, exist_ok=True)
    summary, classes, confusion = [], [], []
    for (dataset, task, model), group in sorted(grouped.items()):
        aggregate, per_class, matrix = metric(group, TASK_LABELS[task])
        common = {"dataset": dataset, "qa_type": task, "model": model}
        summary.append({**common, **aggregate})
        classes.extend({**common, **item} for item in per_class)
        confusion.extend({**common, "gold": gold, "prediction": prediction, "count": matrix[gold, prediction]}
                         for gold in TASK_LABELS[task] for prediction in (*TASK_LABELS[task], "invalid"))
    (out / "summary.json").write_text(json.dumps({"groups": summary, "rejected_rows": len(rejected)},
                                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(out / "per_class.csv", ["dataset", "qa_type", "model", "label", "support", "precision", "recall", "f1"], classes)
    write_csv(out / "confusion.csv", ["dataset", "qa_type", "model", "gold", "prediction", "count"], confusion)
    with (out / "per_sample.jsonl").open("w", encoding="utf-8") as writer:
        for item in per_sample:
            writer.write(json.dumps(item, ensure_ascii=False) + "\n")
    with (out / "rejections.jsonl").open("w", encoding="utf-8") as writer:
        for item in rejected:
            writer.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"Wrote {len(summary)} evaluation groups and {len(rejected)} rejected rows")


if __name__ == "__main__":
    main()

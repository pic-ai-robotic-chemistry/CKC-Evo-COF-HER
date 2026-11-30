# Evaluate HER predictions

Run the commands from the repository root. The inference runner reads the
90-question literature benchmark. Both benchmarks accept predictions from a
compatible runner.

## Local literature inference

Use Python 3.10 and install the pinned local generation dependencies.

```bash
python -m pip install -r requirements.txt -r scripts/04_evaluation/requirements-local.txt
```

To use the official Spark Chemistry snapshot, install Git LFS and check
out the pinned ModelScope commit. Review its custom Python files before
running with `--trust-remote-code`.

```bash
git clone --no-checkout https://www.modelscope.cn/iflytek/Spark-Chemistry-X1-13B.git ../Spark-Chemistry-X1-13B
git -C ../Spark-Chemistry-X1-13B lfs install --local
git -C ../Spark-Chemistry-X1-13B checkout --detach 3eb76f9456baf87f78161fe6725bb3dc21849457
python scripts/04_evaluation/run_her_inference.py --model ../Spark-Chemistry-X1-13B --trust-remote-code --dtype float32 --output data/private/evaluation/spark_base.jsonl
```

The local runner loads safetensors weights and uses the tokenizer's chat
template. Spark uses its configured end-of-turn token and an 8,192-token
generation budget. Other supported models default to 1,024 generated tokens.
Use `--device` and `--max-tokens` to select the run settings. For a compatible
Hugging Face chat model specify `--source huggingface --model OWNER/MODEL
--revision COMMIT_SHA`. ModelScope custom models should use the pinned local
checkout shown above. Standard ModelScope models can use `--source modelscope`.

## Deployed literature model

For a service that requires authentication, set `HER_EXPERT_API_KEY` in the
process environment. Use HTTPS for a remote API and HTTP only for local
loopback. Pass the final chat endpoint URL.

```bash
python scripts/04_evaluation/run_her_inference.py --endpoint http://127.0.0.1:8000/v1/chat/completions --model my-her-expert --output data/private/evaluation/expert_predictions.jsonl
```

## Scoring

Provide one prediction JSONL row per case with `sample_id`, `model` and
`response`. An explicit null response is counted as invalid. When the model
field is absent, pass `--model` to the evaluator. The evaluator reads the
fixed answer key for the requested benchmark and rejects missing or unknown
IDs, duplicates and embedded gold labels.

```bash
python scripts/04_evaluation/evaluate_predictions.py --dataset literature_90 --predictions data/private/evaluation/expert_predictions.jsonl --output-dir data/private/evaluation/literature_metrics
python scripts/04_evaluation/evaluate_predictions.py --dataset wet_lab_18 --predictions data/private/evaluation/wet_lab_predictions.jsonl --output-dir data/private/evaluation/wet_lab_metrics
```

The 18 COF reference supplies material names, measured rates and labels
rather than model-ready prompts. Generate predictions with your experimental
input protocol, then align them to the supplied sample IDs.
[Benchmark files](../../data/test/README.md)

Outputs are accuracy, balanced accuracy, macro F1, per-class metrics, a
confusion matrix and an item-by-item audit.

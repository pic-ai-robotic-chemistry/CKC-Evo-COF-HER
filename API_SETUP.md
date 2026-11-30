# Run the article examples with a model API

We include two published articles to demonstrate our extraction and reasoning workflows. The example runner sends a non-streaming Chat Completions request with the model name and a single user message. The configuration template uses the iFlytek Spark endpoint with `spark-x2.6`. You can also use another endpoint that supports the same request format.

## Configure and run the examples

1. Copy [`.env.example`](.env.example) to `.env` in the repository root. Git ignores `.env`.
2. Set `CKC_EVO_API_KEY` to your API key.
3. Leave `CKC_EVO_ROOT` empty to use the repository containing the runner, or set it to the repository's absolute path.
4. Set `CKC_EVO_API_URL` to the full endpoint URL ending in `/chat/completions` and `CKC_EVO_API_MODEL` to the model name. If you use `CKC_EVO_API_BASE_URL`, leave `CKC_EVO_API_URL` unset. The runner appends `/chat/completions` to the base URL.
5. Install the pinned dependency and run the example from the repository root.

```bash
python -m pip install -r requirements.txt
python scripts/run_example.py
```

The default run uses `nat_commun_2024_50839_3` for both extraction tasks,
`global_best` and `same_monomer_best`. Use `--tasks` to select a subset.
Use `--root`, `--env-file` or `--output-dir` to override the defaults. The
runner resolves relative paths against the selected repository root.

## Run a reasoning task with your own template

Select `two_node` with `--two-node-template` or `multi_node` with
`--multi-node-template`. Save your UTF-8 templates under the Git-ignored
`data/private/` directory. See the [reasoning data guide](scripts/03_training_data/README.md)
for template fields and response formats.

```bash
python scripts/run_example.py --example nat_commun_2023_36338_x --tasks multi_node --multi-node-template data/private/multi_node.md --output-dir data/private/bandgap_example
```

You can also pass an absolute directory to `--example` if it contains `article.md` and the structured input files for the selected tasks.

## Read the output

By default, each task writes `<task>_queries.jsonl`, `<task>_responses.jsonl` and `<task>_parsed.jsonl` to the Git-ignored directory `data/private/example_run/`. The response rows record the endpoint, requested and returned model names, prompt SHA-256, response ID, finish reason, usage and UTC timestamp. The API key is omitted from those rows. If parsing fails after the API returns an answer, the command exits with an error and keeps the saved answer for inspection.

- **Two-node reasoning.** The runner writes `two_node_normalized.jsonl` and rejection logs from normalization and extraction. It extracts band-gap and HER reasoning from the visible answer and discards the provider's separate `reasoning_content` field. For standalone commands, see the [two-node guide](scripts/03_training_data/two_node/README.md).
- **Multi-node reasoning.** The runner writes `multi_node_split.jsonl` and `multi_node_split_rejections.jsonl`. The [stage splitter](scripts/03_training_data/multi_node/split_reasoning.py) produces the crystallinity, BET, HER and comprehensive-analysis stages in order when the source fields meet the corresponding criteria.

Both reasoning tasks write `training_candidates.jsonl` and `training_candidates_rejections.jsonl`. Each sample record includes `query`, `think`, `answer`, the DOI and a source hash. Multi-node rows also record `chain_id`, `stage_index`, `previous_sample_id`, `chain_complete` and `missing_stages`. The `qc_flags` field identifies issues such as a target rate mentioned in the reasoning or an incomplete chain.

## What the examples demonstrate

Check parsed outputs and reasoning samples against the article and the two supplied extraction views. Different model runs can yield different records. A run at the scale of the paper also requires checking the model responses, validating the sources and reconciling the sample counts.

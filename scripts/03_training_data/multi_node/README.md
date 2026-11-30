# Multi-node reasoning and HER prediction data

The progressive branch constructs up to four linked question–answer samples per structured record, in this order (`crystallinity` → `BET` → `HER_performance` → `comprehensive_analysis`). The HER node uses material identity, monomers, synthesis, available structural characterization, and HER **test conditions** (cocatalyst, solvent, sacrificial agent, irradiation). It excludes the measured HER rate and HER class from the question.

## Generate queries with your own template

Provide a UTF-8 template. The builder supports `{COF_data}` for the cleaned
structured record, `{text}` for the article Markdown, and `{cof_name}`,
`{BET_label}`, and `{performance_label}` for record fields. Include any
BET and HER instructions in your template. Pass `--template` when running
[`build_queries.py`](build_queries.py) directly.

For the article example, configure `.env` as described in the
[API setup guide](../../../API_SETUP.md) and supply your template.

```powershell
python scripts/run_example.py --example nat_commun_2023_36338_x --tasks multi_node --multi-node-template data/private/multi_node.md --output-dir data/private/bandgap_example
```

For a batch of **global-best-schema** structured records, provide the corresponding article Markdown files as `<meta_data.folder>.md`:

```powershell
python scripts/run_example.py --tasks multi_node --multi-node-template data/private/multi_node.md --input-records data/private/global_best.jsonl --markdown-dir data/private/article_markdown --output-dir data/private/multi_node_batch
```

`CKC_EVO_ROOT` or `--root` resolves these arguments to absolute paths. `--input-records` also accepts an absolute path to the source JSONL. The batch option currently supports this structured schema only; other structured schemas need their own adapter. Each row requires its matching article Markdown file. The runner saves model responses before parsing, so a failed response can be examined without losing the raw output.

## Response format and saved responses

The parser reads the eight response tags listed in
[`MULTI_TAGS`](../../parse_model_responses.py). To process saved responses,
run the following from the repository root.

```bash
python scripts/parse_model_responses.py --task multi_node --input data/private/multi_node_responses.jsonl --output data/private/multi_node_parsed.jsonl
python scripts/03_training_data/multi_node/split_reasoning.py --input data/private/multi_node_parsed.jsonl --output data/private/multi_node_split.jsonl
python scripts/03_training_data/assemble_training_samples.py --multi-node-split data/private/multi_node_split.jsonl --output data/private/training_candidates.jsonl
```

For previously split responses, [`normalize_historical_split.py`](normalize_historical_split.py)
preserves the stored reasoning and target fields. The assembler rejects targets
that disagree with the structured source. Derived label fields inside structural
records are excluded from HER questions.

Outputs include `multi_node_queries.jsonl`, `multi_node_responses.jsonl`, `multi_node_parsed.jsonl`, `multi_node_split.jsonl`, `training_candidates.jsonl`, and `her_prediction_candidates.jsonl`. The last file contains only the `HER_performance` node from each chain. Each sample record includes `query`, `think`, `answer`, `chain_id`, `stage_index`, `previous_sample_id`, source DOI/hash, quality flags, and `review_status=pending_expert_review`. These files are generated under the ignored `data/private/` directory.

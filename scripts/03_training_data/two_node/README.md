# Two-node reasoning data

The builder fills `{material_info_str}` and `{md_content}` in your UTF-8
template with a summary of the structured COF record and the article Markdown,
respectively. Pass `--template` when running [`build_queries.py`](build_queries.py)
directly. Save templates, generated queries, responses and reasoning samples under
Git-ignored `data/private/`.

## Run the included article example

Configure `.env` as described in [`API_SETUP.md`](../../../API_SETUP.md) and supply your template.

```powershell
python scripts/run_example.py --example nat_commun_2023_36338_x --tasks two_node --two-node-template data/private/two_node.md --output-dir data/private/two_node_example
```

`CKC_EVO_ROOT` may point to the absolute path of this repository on another machine; all input and output paths are resolved against that root. The example article has an independently reported 2.20 eV band gap. The command writes `two_node_queries.jsonl`, `two_node_responses.jsonl`, `two_node_normalized.jsonl`, `two_node_parsed.jsonl`, `training_candidates.jsonl` and corresponding rejection logs under `data/private/two_node_example/`.

For an existing crawler return, run the processing stages separately:

```powershell
python scripts/03_training_data/two_node/prepare_crawl_results.py --input data/private/crawler_returns.jsonl --output data/private/two_node_normalized.jsonl
python scripts/03_training_data/two_node/extract_reasoning.py --input data/private/two_node_normalized.jsonl --output data/private/two_node_parsed.jsonl
python scripts/03_training_data/assemble_training_samples.py --two-node data/private/two_node_parsed.jsonl --output data/private/two_node_candidates.jsonl
```

The visible answer uses `[Band Gap Analysis]` and
`[Final Conclusion - Band Gap]` for the band-gap sections, and
`[HER Label Explanation]` and `[Final Conclusion - HER]` for the HER sections.
The parser reads the classes from `<Band_Gap_Label>…</Band_Gap_Label>` and
`<HER_Label>…</HER_Label>`. It validates classes against known source labels and keeps the source record in `original_data`. The assembler writes `query`, `think`, `answer`, `sample_id`, `chain_id`, `stage_index`, `previous_sample_id`, `qc_flags` and `review_status`. A classified source band gap produces a band-gap sample followed by an HER sample. If band-gap evidence is unavailable, only an HER sample is emitted and its chain is marked incomplete. The samples require scientific and evidence review before use as training data.

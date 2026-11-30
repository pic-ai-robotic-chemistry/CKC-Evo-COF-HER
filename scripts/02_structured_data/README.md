# 2. Literature to structured material–condition records

We extract structured records from the literature in two ways. **Global best** selects the highest reported HER material in one paper; **best per monomer combination** inventories distinct monomer sets and selects the strongest material/condition instance within each set. Prompt builders are in [`global_best/build_queries.py`](global_best/build_queries.py) and [`same_monomer_best/build_queries.py`](same_monomer_best/build_queries.py). They default to the [licensed real-paper example](../../examples/README.md#2024-example), which includes both structured extraction views.

The public builders create prompt queries only and do not call a model.

To call the configured API instead of supplying response JSONL manually, run [`run_example.py`](../run_example.py) after setting `.env`. The script computes absolute paths from the configured repository root, sends queries and saves raw and parsed results under `data/private/example_run/`.

After tag parsing, run [`process_extraction_results.py`](process_extraction_results.py) on each view. The API example runner does this automatically and writes `global_best_structured.jsonl` or `same_monomer_best_structured.jsonl` plus a `_rejections.jsonl` file. For crawler responses processed separately:

```powershell
python scripts/parse_model_responses.py --task global_best --input data/private/global_responses.jsonl --output data/private/global_parsed.jsonl
python scripts/02_structured_data/process_extraction_results.py --task global_best --input data/private/global_parsed.jsonl --output data/private/global_structured.jsonl
python scripts/parse_model_responses.py --task same_monomer_best --input data/private/monomer_responses.jsonl --output data/private/monomer_parsed.jsonl
python scripts/02_structured_data/process_extraction_results.py --task same_monomer_best --input data/private/monomer_parsed.jsonl --output data/private/monomer_structured.jsonl
```

The [official structured export](../../data/structured/README.md) contains
1,518 source rows, 1,230 quantified conventional HER rows and 1,114
classifiable rows. Use `python verify_dataset.py` from the repository root
to verify those JSONL files. The extraction examples produce the separate
global-best and best-per-monomer views.

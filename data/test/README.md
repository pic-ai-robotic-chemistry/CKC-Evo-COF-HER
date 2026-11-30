# HER benchmarks

| File | Rows | Fields and use |
|---|---:|---|
| [her_literature_90_inputs.jsonl](her_literature_90_inputs.jsonl) | 90 | `sample_id` and model-ready `messages`. |
| [her_literature_90_gold.jsonl](her_literature_90_gold.jsonl) | 90 | `sample_id` and `target`. There are 30 examples in each class. |
| [her_literature_90_sources.jsonl](her_literature_90_sources.jsonl) | 90 | `sample_id` and `doi`. The source archive provides 29 non-null DOIs across 14 papers. The other 61 rows use JSON null. |
| [her_wet_lab_18_inputs.jsonl](her_wet_lab_18_inputs.jsonl) | 18 | `sample_id` and `cof_name`. Use these IDs to align predictions produced with your experimental input protocol. |
| [her_wet_lab_18_gold.jsonl](her_wet_lab_18_gold.jsonl) | 18 | `sample_id`, `cof_name`, measured `her_mmol_g_h` and `target`. There are 8 low, 5 medium and 5 high records. |

The classes are low (r ≤ 5), medium (5 < r ≤ 20) and high (r > 20), where
r is in mmol g⁻¹ h⁻¹. The wet-lab input file contains material identifiers.

Keep the gold files out of model input. Each scoring run requires one
prediction row for every fixed ID in the selected benchmark.
[Run inference and score predictions](../../scripts/04_evaluation/README.md)

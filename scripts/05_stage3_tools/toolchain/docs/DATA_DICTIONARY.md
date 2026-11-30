# Data dictionary

CSV shapes below are rows by columns, excluding the header. Blank SMILES in
identity tables denote unavailable verified structures. Feature matrices are
numeric and complete for the supplied model-ready cohort.

## Fixed inputs

| File | Shape | Records and source |
|---|---:|---|
| `data/monomer_library.csv` | 249 × 10 | Figure 3 monomers. Includes axis role, zero-based `new_index`, `entity_id` such as `Ald-72` or `Ami-90`, names and aliases, canonical SMILES, structure usability and identity evidence. |
| `data/monomer_scope_decisions.csv` | 2 × 8 | Amine-side entries outside the imine scope, with current entity and index, recorded evidence flags, and rationale. |
| `data/candidate_scope_6494.csv` | 6,494 × 11 | Cohort candidate IDs, paired monomer coordinates, names and SMILES, both-structure verification flag, model-input-availability flag and scope status. |
| `data/HER_model_input.csv` | 6,023 × 332 | Current candidate key plus 331 prepared structure and property features aligned to the frozen model. Property slots are inference inputs, not measured HER. |
| `data/mechanism_features.csv` | 6,023 × 63 | Current candidate key plus 62 monomer or pair structure descriptors used by the frozen mechanism tool. Does not include candidate reaction conditions or HER measurements. |
| `data/figure3_reference_candidates.csv` | 5 × 5 | Frozen Figure 3 candidate names and measured HER ranks from the experimental source table, with both canonical SMILES and pair UIDs based on the Figure 3 monomer axes. Not derived from the computed shortlist. Read only with `--check-figure3`. |
| `data/rules.json` | JSON | Frozen eligibility, mechanism predicates and support scaling, ranking weights, motif rules, family penalty and tie-break. |
| `model/HER_structure_property_OOF_XGBoost.joblib` | Joblib | Fitted three-class classifier; inference only. |
| `model/feature_names.csv` | 331 × 1 | Input feature names in frozen model order. |
| `model/label_mapping.json` | JSON | Encoded class labels for the fitted classifier. |

Candidate scope values are `model_ready_exact_identity`,
`identity_or_feature_pending`, and `out_of_scope_nitrile_only`, with 6,023,
328, and 143 records, respectively.
The two matrix files cover exactly the candidates with the first status.
`both_structures_verified` means both canonical monomer structures are
available; it does not imply that the pair already has compatible model
inputs. The latter is tracked separately by `model_input_available`.

## Code and generated results

| Script | Output | Recorded data |
|---|---|---|
| `prepare_inputs.py` | `01_input_summary.json` | Monomer, cohort and feature-matrix counts and current indexing scheme. |
| `prepare_inputs.py` | `model_ready_candidates.csv`, `identity_or_feature_pending.csv`, `out_of_imine_scope_nitrile_only_143.csv` | Three disjoint subsets of the candidate identity table; columns unchanged. |
| `score_her.py` | `HER_scores.csv` | Candidate key, XGBoost prediction `HER_ML_gate` and three unitless class probabilities. |
| `score_her.py` | `02_HER_summary.json` | Inference cohort, feature count, label source, class counts and label assignment. |
| `apply_toolchain.py` | `HER_label_gate.csv` | Candidate key, `HER_ML_gate`, Boolean `mechanism_eligible` and reason. |
| `apply_toolchain.py` | `mechanism_evidence_nonlow.csv` | `HER_ML_gate` for candidates admitted by the HER gate; mechanism decision and electronic family, normalized category support, category decisions, triggered rule IDs, signed ranking contributions and total mechanism ranking score. Structured fields are JSON encoded in the CSV. |
| `apply_toolchain.py` | `top5_candidates.csv` | Selection rank, candidate and monomer IDs, names and SMILES, family, mechanism ranking score, actual repeat-family penalty and adjusted selection score. |
| `apply_toolchain.py` | `03_toolchain_summary.json` | Stage counts, numbers of active rules/terms, current selected IDs and selection formula. |
| `validate_release.py` | `VALIDATION_REPORT.json` | HER label and gate checks; mechanism predicate, support and score recomputation from the supplied feature matrix; selection and stored structure collision checks. No Figure 3 reference is read. |
| `validate_release.py --check-figure3` | `FIGURE3_COMPARISON.json` | Optional comparison after standard validation: identity-set match, measured-order agreement and mismatched or unmatched candidate UIDs. |

`HER_ML_gate` is the categorical prediction (`low`, `medium`, or `high`)
from the downstream frozen XGBoost HER classifier. It is neither the
upstream expert LLM's label nor an experimental HER value. The separate
Boolean `mechanism_eligible` is true for `medium` and `high` only.

`run_all.py` runs the four stages. `mechanism_tool.py` interprets
`data/rules.json` and implements representative selection.

## Rule documentation

- `EXECUTABLE_RULES.md`: human-readable listing of the implemented rules.
- `active_rule_registry.csv` (43 × 15): active predicate IDs, mechanism labels,
  source class, direction, signed weight and available statistical evidence.
- `rule_provenance_registry.csv` (348 × 24): broader source and evidence
  registry. Its entries are not all executed; `data/rules.json` is authoritative
  for execution.

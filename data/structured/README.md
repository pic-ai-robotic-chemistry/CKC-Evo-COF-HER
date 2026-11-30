# Structured COF literature data

The files in this directory are UTF-8 JSON Lines (JSONL), with one JSON object
per source row. They retain reported material, condition and performance
information. The two HER subsets carry the same records and fields as the
full file for their shared `record_id` values.

| File | Records | Material groups | Distinct DOIs | Contents |
|---|---:|---:|---:|---|
| [cof_all_records.jsonl](cof_all_records.jsonl) | 1,518 | 1,216 | 276 | Full export of the three source datasets (211 + 771 + 536 rows), including non-HER applications and records that report material properties only. |
| [cof_quantified_photocatalytic_her.jsonl](cof_quantified_photocatalytic_her.jsonl) | 1,230 | 1,029 | 246 | Conventional photocatalytic hydrogen evolution (HER) records with quantified measurements. Read each measurement's unit and type before comparing values. |
| [cof_her_classification.jsonl](cof_her_classification.jsonl) | 1,114 | 933 | 235 | Subset with classifiable catalyst-mass-normalized HER rates. Each row has a `her.grade` of `low`, `medium`, or `high`. |

[schema_summary.json](schema_summary.json) summarizes counts, membership rules,
thresholds and fields.

## HER subsets and labels

The quantified subset corresponds to
`her.has_quantified_photocatalytic_her == true` in the full file. Use that
flag for membership. The broader `her.screening_status` also marks 32 records
as `included` for other hydrogen-producing reaction scopes (19 coupled
reactions, 11 overall water splitting, and 2 assisted hydrogen evolution).
These 32 records are outside the conventional HER subset. The quantified
subset has 116 rows without a class, including records that report a total
amount, an absolute or area-normalized rate, or a yield instead of a mass-normalized rate.

For the classification subset, the thresholds apply to the rate
`r` in μmol g⁻¹ h⁻¹:

| Label | Rate | Records |
|---|---|---:|
| `low` | `r ≤ 5000` | 521 |
| `medium` | `5000 < r ≤ 20000` | 342 |
| `high` | `r > 20000` | 251 |

These are **record counts**. The 1,114 classified records contain 1,116
measurements because two records each contain two measurements in the same
class. The full export has 404 records with `her.grade: null`.

## Key fields

| Field | Meaning |
|---|---|
| `record_id` | Unique identifier for the source row. Use it to join or check membership across the three files. |
| `material_id` | Material grouping within a DOI. Multiple rows may share the same group. |
| `source` | Reports the DOI, original JSONL filename and line number, source document filename, and original-record SHA-256. |
| `material`, `synthesis`, `post_synthetic_modification`, `characterization` | Material and monomer identities, synthesis details, modifications and reported characterization. |
| `applications` | Source reaction types, test conditions and reported performance. The original reported values and units are retained here. |
| `her` | Reaction scope, screening status, reason, subset flag, record grade, and the array of measurements. Measurements retain their type and unit. `normalization_evidence`, when present, records the basis for a unit conversion. |

JSON `null` denotes an unavailable value or a source missing-value
placeholder. A literal string such as `"None"` is retained as reported.
For activation methods, `synthesis.activation_method_status` distinguishes
`field_absent`, `field_present_missing_value`, and `method_reported`.
HER rates are tied to the reported test conditions, including light source,
cocatalyst and sacrificial agent where available.

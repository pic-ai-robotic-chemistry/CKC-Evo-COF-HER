# CKC-Evo imine-COF screening toolchain

This package starts from the released [6,494-candidate table](data/candidate_scope_6494.csv),
monomer coordinates from Fig. 3, two prepared feature matrices, a frozen
XGBoost classifier and executable rules. It reproduces the downstream
HER eligibility gate, mechanism evaluation and representative selection
for comparison with Fig. 3.

## Run

Use Python 3.10. From this package directory:

```bash
python -m pip install -r requirements.txt
python code/run_all.py
python code/validate_release.py --check-figure3
```

The last command is optional. Use a trusted copy of the package when loading
the included joblib model. After installing dependencies, the workflow
requires no external files or network services.

## Cohort and workflow

| Stage | Candidates |
|---|---:|
| Released candidate IDs | 6,494 |
| Ready for HER classification | 6,023 |
| Pending identity or features | 328 |
| Outside the imine scope | 143 |
| Non-low HER predictions evaluated by the mechanism gate | 1,637 |
| Pass mechanism gate | 1,515 |
| Selected representatives | 5 |

The two zero-based monomer axes contain 124 aldehydes and 125 amine-side
entries. The ID is `125 * new_aldehyde_index + new_amine_index`.

The maximum-probability XGBoost class is recorded as `HER_ML_gate`.
4,386 low predictions are excluded. 1,463 medium and 174 high predictions
enter evaluation with 43 mechanism rules. The ranking uses 18 nonzero
continuous terms and motif-pair bonuses. Representative selection applies
a penalty of 1.5 per previously selected member of the same electronic
family. Exact ties are resolved by ascending candidate ID.

The validator recomputes mechanism evidence from the released features.
The optional Fig. 3 comparison matches the set of five candidate identities.

The workflow starts at the released cohort and matrices. Feature
reconstruction from raw structures and model training are outside scope.

[Data dictionary](docs/DATA_DICTIONARY.md) ·
[Methods and scope](docs/METHODS_AND_SCOPE.md) ·
[Top-5 output](results/top5_candidates.csv) ·
[Fig. 3 comparison](results/FIGURE3_COMPARISON.json)

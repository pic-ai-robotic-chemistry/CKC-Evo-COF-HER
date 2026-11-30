# Third-stage imine-COF screening

The toolchain reproduces downstream HER classification, mechanism screening,
and the selection of five representatives for comparison with Fig. 3.
It starts from the released candidate table and prepared feature matrices.
The frozen XGBoost classifier is included in the package.
[Package guide](toolchain/README.md)

## Run

Use Python 3.10. From the public repository root:

```bash
python -m pip install -r scripts/05_stage3_tools/toolchain/requirements.txt
python scripts/05_stage3_tools/toolchain/code/run_all.py
python scripts/05_stage3_tools/toolchain/code/validate_release.py --check-figure3
```

The last command is optional. It compares the shortlist with the experimental
reference after the default validation. It leaves the selected identities
and order intact.

## Expected results

The release contains 6,494 candidate IDs. Of these, 6,023 have verified stored
structures and both feature matrices, 328 are pending identity or features, and
143 are outside the imine scope. The classifier assigns 4,386 low, 1,463 medium
and 174 high labels. The 1,637 non-low candidates enter mechanism evaluation.
Of those, 1,515 pass. The selected IDs, in order, are
`9090, 1127, 12749, 1750, 6193`.
[Top-5 output](toolchain/results/top5_candidates.csv)

The optional comparison matches all five Fig. 3 candidate identities.
[Fig. 3 comparison report](toolchain/results/FIGURE3_COMPARISON.json)

[Methods and scope](toolchain/docs/METHODS_AND_SCOPE.md) ·
[Data dictionary](toolchain/docs/DATA_DICTIONARY.md)

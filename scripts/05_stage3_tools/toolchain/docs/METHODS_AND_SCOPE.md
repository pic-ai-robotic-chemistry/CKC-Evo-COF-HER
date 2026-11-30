# Methods and scope

## HER eligibility

The released cohort uses the zero-based monomer coordinates from Fig. 3.
The two feature matrices cover the same 6,023 candidates. The candidate table
also records 328 pending cases and 143 outside the imine scope. These two
groups have no HER predictions.

The frozen three-class XGBoost HER classifier maps a candidate's 331 prepared
structure and property features to low, medium and high class probabilities.
Its maximum-probability class is recorded as `HER_ML_gate`. This is a new
prediction from the downstream classifier, not the upstream expert LLM's
candidate label. A low label excludes the candidate from the mechanism stage;
medium and high are treated alike.
Neither the predicted probability nor any measured HER value enters the
mechanism ranking score.

## Mechanism evaluation and representative selection

The structure-based gate evaluates Framework Formation, Light Harvesting,
Charge Transport & Separation, and Surface Reaction & Interface. There are
43 active predicates: 30 data-mined associations and 13 expert mechanism
rules. A category's gate support is the signed sum of triggered rule weights,
normalized by the category scale and clipped to `[-1, 1]`. Framework
Formation, Charge Transport & Separation and Surface Reaction & Interface
require positive support; Light Harvesting requires nonnegative support.

Gate support and ranking scores have different purposes. A retained candidate
is ranked by the sum of 18 nonzero weighted continuous structure terms and
the applicable electronic motif-pair bonus, if any. At each selection round,
the tool subtracts `1.5 * prior_selected_count_in_family` from the mechanism
ranking score. This is a soft penalty, not a rule that allows at most one
candidate per family. Exact score ties are resolved by ascending Figure 3
`candidate_index`.

## Validation and Figure 3 reference

The frozen Figure 3 reference is used only by the optional
`validate_release.py --check-figure3` command. It contains the experimental
figure's five candidate identities and measured HER ranks, with UIDs
based on the Figure 3 monomer axes. The comparison
requires the candidate UID and both stored canonical SMILES to agree,
irrespective of order. Mechanism selection order and measured HER order
are reported separately: BT-TPDA and 2BT-CZ exchange positions 3 and 4.
The default workflow is independent of the reference file, and neither
successful nor failed comparison can change the shortlist.

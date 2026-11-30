# CKC-Evo-COF-HER

CKC-Evo (chemical-knowledge co-evolution) combines literature-derived mechanistic
reasoning with wet-lab feedback to guide the discovery of covalent organic
frameworks (COFs) for photocatalytic hydrogen evolution (HER).

## Data construction

The data workflow turns COF literature into structured records that connect
building blocks and synthesis conditions with material properties and HER
performance. These records and the associated article text provide inputs for
assembling mechanistic reasoning samples for review. Browse the [literature metadata](data/literature/README.md),
[structured records and schema](data/structured/README.md), and
[reasoning-data construction guide](scripts/03_training_data/README.md).

## Wet-lab-guided knowledge evolution

The study uses feedback from three experimental rounds, with six COFs per
round, to test and revise the mechanistic relationships learned from the
literature. A separate set of 18 held-out COFs provides independent evaluation.
The repository includes the [wet-lab benchmark](data/test/README.md), with
measured HER rates and reference classes, and the [benchmark scoring tools](scripts/04_evaluation/README.md#scoring).

## Dependencies by workflow

The installation and run commands use Python 3.10.

| Workflow | Python dependencies | Additional setup |
|---|---|---|
| Literature screening, structured extraction, and reasoning-sample construction | [Root `requirements.txt`](requirements.txt) | Hosted API calls require an internet connection and your own credentials. [API setup](API_SETUP.md) |
| Local Chem-Spark inference on the literature HER benchmark | [Root `requirements.txt`](requirements.txt) and [`requirements-local.txt`](scripts/04_evaluation/requirements-local.txt) | Download the base-model weights. The pinned ModelScope checkout uses Git LFS. [Local inference setup](scripts/04_evaluation/README.md#local-literature-inference) |
| Mechanism-constrained COF screening (offline Stage 3) | [Toolchain `requirements.txt`](scripts/05_stage3_tools/toolchain/requirements.txt) | After installation, screening runs offline on a CPU with the included XGBoost classifier. |

## Workflow guides

| Task | Entry point |
|---|---|
| Verify the 1,518 structured COF records, 1,230 quantified conventional HER records and 1,114 classified records | [Structured data](data/structured/README.md) |
| Screen literature by title and abstract, and join an approved DOI split | [Literature screening](scripts/01_literature_screening/README.md) |
| Extract global-best and best-per-monomer records from articles | [Structured-data construction](scripts/02_structured_data/README.md) |
| Assemble reasoning samples from model responses for expert review. | [Reasoning data construction](scripts/03_training_data/README.md) |
| Run and score the 90-question literature benchmark or score predictions for the 18 COF wet-lab reference | [HER evaluation](scripts/04_evaluation/README.md) |
| Run Stage 3 screening on the 6,494-candidate cohort. | [Stage-three screening](scripts/05_stage3_tools/README.md) |
| Try the builders on two attributed literature examples | [Reproduction examples](examples/README.md) |

To validate the released structured data, run `python verify_dataset.py` from
the repository root.

## Use your own data

- **Literature screening and extraction.** Supply a JSONL file with one paper per
  line and a DOI, title, and abstract for screening. For extraction, pair the
  corresponding input JSONL with the article text in Markdown.
  [Example screening input](examples/real_literature/nat_commun_2023_36338_x/paper_input.jsonl) ·
  [Screening guide](scripts/01_literature_screening/README.md) ·
  [Extraction examples](examples/README.md)
- **Reasoning-data construction.** Supply your own prompt templates and
  structured records with matching article text, or start from saved model
  responses. [Input formats and commands](scripts/03_training_data/README.md)
- **HER benchmark scoring.** Supply one prediction JSONL row for each
  `sample_id` in the selected benchmark. Each row includes the model's response.
  [Benchmark inputs and reference labels](data/test/README.md) ·
  [Prediction format and scoring commands](scripts/04_evaluation/README.md#scoring)
- **Stage 3 screening.** The demo uses a candidate table and separate
  precomputed HER and mechanism feature matrices with matching `candidate_index`
  values. Applying the toolchain to a new cohort requires preparing compatible
  features and adapting the fixed-cohort checks. Raw structures alone are
  insufficient. [Released input tables and schemas](scripts/05_stage3_tools/toolchain/docs/DATA_DICTIONARY.md#fixed-inputs)

## Offline Stage 3 demo

The demo uses the candidate table, precomputed feature tables, and the XGBoost
classifier included in this repository. From the repository root, install the
toolchain dependencies and run the screening.

```bash
python -m pip install -r scripts/05_stage3_tools/toolchain/requirements.txt
python scripts/05_stage3_tools/toolchain/code/run_all.py
```

The expected output lists five candidates in order of priority for experimental
testing (`9090, 1127, 12749, 1750, 6193`).
[Shortlist CSV](scripts/05_stage3_tools/toolchain/results/top5_candidates.csv)

To compare the five selected identities with Fig. 3, run the optional check.

```bash
python scripts/05_stage3_tools/toolchain/code/validate_release.py --check-figure3
```

In a test on macOS 15.8.3 with Python 3.10.14 and the dependencies already
installed, screening took 9.5 seconds and the optional Fig. 3 check took
2.3 seconds. These timings exclude dependency installation.

## Models and reproduction scope

**Base model.** We used iFLYTEK Spark Chemistry-X1-13B as the base model.
For local inference, use the ModelScope revision specified in the
[HER evaluation guide](scripts/04_evaluation/README.md). Base-model weights
are available separately, including from the
[Hugging Face repository hosted by `licyk`](https://huggingface.co/licyk/Spark-Chemistry-X1-13B).

**Offline reproduction.** The demo runs downstream HER classification and
screening using the candidate table and precomputed feature tables. The
mechanism tool screens candidates using their features and selects
five COFs to prioritize for experimental validation. Fig. 3 gives the ranking of those five COFs by their measured HER rates.
[Fig. 3 comparison report](scripts/05_stage3_tools/toolchain/results/FIGURE3_COMPARISON.json)

The upstream Model-Exp screening, feature generation from raw structures,
and original model training are outside the scope of the demo.

**Build training data and train a model.** We release structured COF records
used for training-data construction and the key workflow code. Run Chem-Spark
locally for [benchmark inference](scripts/04_evaluation/README.md#local-literature-inference),
or serve it through a compatible Chat Completions endpoint for the
[API-based workflows](API_SETUP.md). Use your own prompt templates to generate
responses or process saved responses with the
[reasoning-data scripts](scripts/03_training_data/README.md). Review the
assembled samples and use your own fine-tuning code and configuration to train
a model on them.

**Release contents.** We provide structured records, benchmark inputs and
reference labels, tools for assembling reasoning samples, and the
inputs and classifier for stage-three screening. The 18-COF wet-lab reference
provides material IDs, measured HER rates, and class labels. The original
reasoning prompts, complete expert-model training datasets, training-run
configurations, fine-tuned checkpoints, and model API credentials are outside
the release scope.

The code uses the [MIT license](LICENSE).

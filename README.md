# CKC-Evo-COF-HER

CKC-Evo (chemical-knowledge co-evolution) guides the discovery of covalent organic
frameworks (COFs) for photocatalytic hydrogen evolution (HER). This repository
provides literature metadata, structured records, HER benchmarks, and a
mechanism screening toolchain.

## Start here

| Task | Entry point |
|---|---|
| Verify the 1,518 structured COF records, 1,230 quantified conventional HER records and 1,114 classified records | [Structured data](data/structured/README.md) |
| Screen literature by title and abstract, and join an approved DOI split | [Literature screening](scripts/01_literature_screening/README.md) |
| Extract global-best and best-per-monomer records from articles | [Structured-data construction](scripts/02_structured_data/README.md) |
| Assemble reasoning samples from model responses for expert review. | [Reasoning data construction](scripts/03_training_data/README.md) |
| Run and score the 90-question literature benchmark or score predictions for the 18 COF wet-lab reference | [HER evaluation](scripts/04_evaluation/README.md) |
| Run Stage 3 screening on the 6,494-candidate cohort. | [Stage-three screening](scripts/05_stage3_tools/README.md) |
| Try the builders on two attributed literature examples | [Reproduction examples](examples/README.md) |

From the repository root, use Python 3.10:

```bash
python verify_dataset.py
python -m pip install -r requirements.txt
```

For the real-paper examples and literature screening, configure your local API
credentials using the [API setup guide](API_SETUP.md). For local HER inference
or the stage-three toolchain, install the respective requirements in a separate
environment.

## Models and reproduction scope

**Base model.** We used iFLYTEK Spark Chemistry-X1-13B as the base model.
For local inference, use the ModelScope revision specified in the
[HER evaluation guide](scripts/04_evaluation/README.md). Base-model weights
are available separately, including from the
[Hugging Face repository hosted by `licyk`](https://huggingface.co/licyk/Spark-Chemistry-X1-13B).

**Reproduction.** Run the base model locally to generate and score predictions
for the 90-question literature benchmark. Use a compatible model API to run the
[article extraction examples](API_SETUP.md). To assemble reasoning samples for
review, use your own prompt templates to generate model responses or process
saved responses.
The [stage-three workflow](scripts/05_stage3_tools/README.md) reproduces screening
using the included candidate cohort and prepared feature tables.

**Release contents.** We provide structured records, benchmark inputs and
reference labels, tools for assembling reasoning samples, and the
inputs and classifier for stage-three screening. The 18-COF wet-lab reference
provides material IDs, measured HER rates, and class labels. The research
prompts for reasoning-data generation, expert-model training data, fine-tuned
checkpoints, and model API credentials are outside the release scope.

The code uses the [MIT license](LICENSE).

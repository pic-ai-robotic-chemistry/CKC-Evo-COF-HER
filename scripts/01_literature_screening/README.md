# 1. Literature to domain corpus

The literature screening workflow has five steps:

1. [`build_queries.py`](build_queries.py) reads DOI/title/abstract metadata and writes model queries.
2. [`run_api.py`](run_api.py) sends those queries to the OpenAI-compatible endpoint configured in the ignored `.env`, saving visible responses and API provenance.
3. [`parse_responses.py`](parse_responses.py) parses the historical `[可以归类]` / `[无法归类]` and `<final_result>` response format, preserving reaction types and marking HER evidence as `explicit`, `possible` (overall water splitting) or `none`.
4. [`deduplicate_papers.py`](deduplicate_papers.py) keeps one row per normalized DOI and withholds conflicting duplicate decisions in a separate file. It writes a count report.
5. [`freeze_paper_split.py`](freeze_paper_split.py) applies the assignments in an approved DOI split manifest to the screened paper records. It checks that each manifest DOI appears only once and matches a paper in the screened domain corpus.
From the repository root, after configuring [`.env`](../../API_SETUP.md), the included licensed real-paper metadata can be processed as follows:

```powershell
python scripts/01_literature_screening/build_queries.py --output data/private/screening/queries.jsonl
python scripts/01_literature_screening/run_api.py --input data/private/screening/queries.jsonl --output data/private/screening/responses.jsonl
python scripts/01_literature_screening/parse_responses.py --input data/private/screening/responses.jsonl --output data/private/screening/decisions.jsonl
python scripts/01_literature_screening/deduplicate_papers.py --input data/private/screening/decisions.jsonl --output data/private/screening/papers.jsonl
```

The default input is the [second real-paper example](../../examples/README.md#2023-example). Use `--input` with a title/abstract JSONL for a larger corpus. Each script accepts `--root`; relative paths resolve from that repository root. Generated queries and responses belong under ignored `data/private/`. For an already approved split manifest, run:

```powershell
python scripts/01_literature_screening/freeze_paper_split.py --papers data/private/screening/papers.jsonl --manifest data/private/screening/approved_her_split.jsonl --output data/private/screening/frozen_her_papers.jsonl
```

The manifest is one JSON object per HER paper with `doi`, `split` (`train`, `test` or `excluded`), `review_status: "approved"` and nonempty `decision_evidence`; excluded papers should also state `exclusion_reason`. `freeze_paper_split.py` rejects repeated DOIs, unknown DOIs, non-domain decisions. Supply a reviewed split manifest for your run. The released 211-paper metadata file lists training source papers only.
The command writes frozen_her_papers.jsonl and frozen_her_papers_counts.json. Each JSONL record includes the normalized DOI, the screening decision and reaction types, and the approved split assignment with its supporting evidence. Records marked excluded also include the reason for exclusion.
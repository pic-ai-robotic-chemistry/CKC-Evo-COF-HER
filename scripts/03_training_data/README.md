# 3. Structured records to training samples

The scripts assemble reasoning samples from model responses for expert review.
The **two-node** workflow links band-gap and hydrogen evolution (HER)
conclusions. The **multi-node** workflow links crystallinity, BET surface area,
HER performance, and an integrated analysis.

## Generate new responses

Supply your own UTF-8 prompt templates. Store them under the Git-ignored
`data/private/` directory. For standalone query generation, pass `--template`
to either builder. For an API run, select the corresponding task in
[`run_example.py`](../run_example.py) and pass its template option.

| Workflow | Builder | API runner option |
|---|---|---|
| Two-node | [`build_queries.py`](two_node/build_queries.py) | `--tasks two_node --two-node-template PATH` |
| Multi-node | [`build_queries.py`](multi_node/build_queries.py) | `--tasks multi_node --multi-node-template PATH` |

See the [two-node](two_node/README.md) and [multi-node](multi_node/README.md)
guides for supported template fields, response formats, and commands.

## Process existing responses

Use [`parse_model_responses.py`](../parse_model_responses.py) to read JSONL rows
with `answer` or `response`. For two-node crawler output, the
[two-node guide](two_node/README.md) shows how to normalize records, extract
reasoning, and assemble samples. For multi-node responses, the
[multi-node guide](multi_node/README.md) also covers splitting saved results.

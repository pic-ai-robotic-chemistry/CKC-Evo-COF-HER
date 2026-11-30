"""
Build title/abstract screening queries from paper metadata JSONL.

"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public_prompt_io import absolute_path, root_path


EXAMPLE = Path("examples/real_literature/nat_commun_2023_36338_x/paper_input.jsonl")
PROMPT = """You are screening scientific article metadata for the COF photocatalysis corpus.
Use only the supplied title and abstract. Decide whether the article concerns a
covalent organic framework (COF or derivative) used for photocatalysis. COF
studies only about adsorption, batteries or non-photocatalytic chemistry are
outside this domain. Do not treat a review as an original research article;
if publication type is uncertain, say so in the evidence for manual review.

If the paper belongs to the domain, report every supported photocatalytic
reaction type, using one or more of: 产氢, 产氧, 全解水, CO2还原, 污染物降解, 有机合成,
固氮, H2O2生产. Distinguish direct hydrogen evolution from overall water
splitting. Give brief evidence from the title or abstract. Do not invent a
reaction type from general COF or photocatalysis language.

Output exactly one decision tag: [可以归类] or [无法归类]. For [可以归类],
follow it with <final_result> containing a JSON object with keys
"光催化反应类型" (string or list of strings) and "判定依据" (string or list).
For [无法归类], give a short reason in <final_result>.

Title: {title}
Abstract: {abstract}
"""


def text_field(row, key):
    value = row.get(key)
    if isinstance(value, list):
        return " ".join(str(part).strip() for part in value if str(part).strip())
    return value.strip() if isinstance(value, str) else ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Repository root for relative paths")
    parser.add_argument("--input", type=Path, help="Paper metadata JSONL; defaults to the licensed example")
    parser.add_argument("--output", type=Path, required=True, help="Private query JSONL")
    args = parser.parse_args()
    root = root_path(args.root)
    source = absolute_path(args.input or EXAMPLE, root)
    output = absolute_path(args.output, root)
    if source == output:
        parser.error("Input and output must differ")
    rows, rejected = [], []
    with source.open(encoding="utf-8-sig") as reader:
        for number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("paper metadata must be an object")
                meta = row.get("meta_data") or row
                doi = str(meta.get("doi") or "").strip()
                title, abstract = text_field(row, "title"), text_field(row, "abstract")
                if not doi or not title or not abstract:
                    raise ValueError("missing DOI, title or abstract")
                rows.append({"doi": doi, "file_name": meta.get("file_name"),
                             "folder": meta.get("folder"), "title": title,
                             "abstract": abstract,
                             "query": PROMPT.format(title=title, abstract=abstract)})
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                rejected.append({"line": number, "reason": str(error)})
    output.parent.mkdir(parents=True, exist_ok=True)
    for path, items in ((output, rows),
                        (output.with_name(output.stem + "_rejections.jsonl"), rejected)):
        with path.open("w", encoding="utf-8") as writer:
            for item in items:
                writer.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"Wrote {len(rows)} queries and {len(rejected)} rejections")


if __name__ == "__main__":
    main()

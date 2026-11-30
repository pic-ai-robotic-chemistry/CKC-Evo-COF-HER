import argparse
import json
import os
import re
from functools import partial
from pathlib import Path

DEFAULT_REPO = Path(__file__).resolve().parents[1]
EXAMPLE_RELATIVE = Path("examples/real_literature/nat_commun_2024_50839_3")
EXAMPLE_DOI = "10.1038/s41467-024-50839-3"

def root_path(value=None):
    return Path(value or os.environ.get("CKC_EVO_ROOT") or DEFAULT_REPO).expanduser().resolve()

def absolute_path(path, root):
    path = Path(path).expanduser()
    return (path if path.is_absolute() else root / path).resolve()

def read_reasoning_template(path):
    template = Path(path).read_text(encoding="utf-8-sig")
    if not template.strip():
        raise ValueError(f"Reasoning template is empty: {path}")
    if "{STEP_5_DYNAMIC_BLOCK}" in template or "{STEP_7_DYNAMIC_BLOCK}" in template:
        raise ValueError("Write the BET and HER instructions directly in the template to replace the dynamic block placeholders")
    return template


def render_reasoning_template(template, fields):
    return re.sub(r"\{(\w+)\}", lambda match: str(fields.get(match[1], match[0])), template)


def args_parser(default_input):
    parser = argparse.ArgumentParser(description="Build literature prompt queries from structured JSONL")
    parser.add_argument("--root", type=Path, help="Repository root; defaults to CKC_EVO_ROOT or script location")
    parser.add_argument("--input", type=Path, help=f"JSONL input; defaults to the real-paper example {default_input}")
    parser.add_argument("--markdown-file", type=Path, help="Single article Markdown; defaults to the real-paper example")
    parser.add_argument("--markdown-dir", type=Path, help="Directory of <folder>.md files for a batch")
    parser.add_argument("--output", type=Path, required=True, help="JSONL output; generated reasoning queries are private")
    return parser

def markdown_for(record, options):
    if options.markdown_dir is not None:
        folder = record.get("meta_data", record).get("folder")
        if not folder:
            raise ValueError("Input record has no meta_data.folder")
        path = options.markdown_dir / (folder + ".md")
    else:
        path = options.markdown_file
        if path == options.example / "article.md":
            doi = record.get("meta_data", record).get("doi")
            if doi != EXAMPLE_DOI:
                raise ValueError("Default example Markdown belongs to a different DOI; pass --markdown-file or --markdown-dir")
    return path.resolve().read_text(encoding="utf-8")

def run(transform, default_input, *, requires_template=False):
    parser = args_parser(default_input)
    if requires_template:
        parser.add_argument("--template", type=Path, required=True, help="Your reasoning template file")
    options = parser.parse_args()
    root = root_path(options.root)
    options.example = root / EXAMPLE_RELATIVE
    options.input = absolute_path(options.input or options.example / default_input, root)
    options.markdown_file = absolute_path(options.markdown_file or options.example / "article.md", root)
    if options.markdown_dir is not None:
        options.markdown_dir = absolute_path(options.markdown_dir, root)
    source = options.input
    destination = absolute_path(options.output, root)
    if source == destination:
        raise ValueError("Input and output must differ")
    if requires_template:
        template_path = absolute_path(options.template, root)
        if template_path == destination:
            parser.error("Template and output must differ")
        try:
            transform = partial(transform, template=read_reasoning_template(template_path))
        except (OSError, ValueError) as error:
            parser.error(str(error))
    destination.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with source.open(encoding="utf-8") as reader, destination.open("w", encoding="utf-8") as writer:
        for number, line in enumerate(reader, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            result = transform(record, markdown_for(record, options))
            if result is None:
                continue
            writer.write(json.dumps(result, ensure_ascii=False) + "\n")
            count += 1
    print(f"Wrote {count} prompt queries to {destination}")


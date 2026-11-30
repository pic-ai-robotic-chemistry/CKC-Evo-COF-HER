"""Build multi-node reasoning queries using a supplied template."""

import argparse
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from public_prompt_io import absolute_path, read_reasoning_template, render_reasoning_template, root_path


class COFPromptGenerator:
    def __init__(self, base_template_path, md_base_path, markdown_file=None):
        self.base_template = read_reasoning_template(base_template_path)
        self.md_base_path = md_base_path
        self.markdown_file = markdown_file

    def _get_safe_val(self, data, *keys, default="N/A"):
        temp = data
        for key in keys:
            if isinstance(temp, dict) and key in temp:
                temp = temp[key]
            else:
                return default
        return temp if temp not in [None, "", "NULL"] else default

    def _clean_data(self, raw_data):

        def flatten_logic(obj):
            if isinstance(obj, dict):
                # 定义要彻底剔除的顶级字段
                exclude_keys = ["labels", "meta_data", "index","COF_type"]
                
                # 摊平 {"value": "xxx"}
                if "value" in obj and len(obj) == 1:
                    val = obj["value"]
                    return val if val not in [None, "", "-"] else None
                
                new_dict = {}
                for k, v in obj.items():
                    if k in exclude_keys:
                        continue
                    res = flatten_logic(v)
                    if res is not None and res != {}:
                        new_dict[k] = res
                return new_dict if new_dict else None
            
            elif isinstance(obj, list):
                new_list = [flatten_logic(i) for i in obj]
                return [i for i in new_list if i is not None]
            
            return obj if obj not in [None, "", "-"] else None

        cleaned = copy.deepcopy(raw_data)
        return flatten_logic(cleaned)

    def generate_prompts_from_item(self, data_item):
        if not data_item: return []

        # 1. 提取必要的字段
        cof_name = self._get_safe_val(data_item, "photocatalyst", "value", default="the COF")
        bet_label = self._get_safe_val(data_item, "labels", "BET_label", "label")
        her_label = self._get_safe_val(data_item, "labels", "HER_label", "label")

        # 2. 清洗数据（此时不含 labels, meta_data, index）
        cleaned_cof_data = self._clean_data(data_item)

        # 3. 读取外部 MD 文本 (仅用于注入 {text} 占位符)
        folder_val = self._get_safe_val(data_item, "meta_data", "folder", default="")
        md_content = "No additional background text provided."
        if self.markdown_file is not None:
            md_content = self.markdown_file.read_text(encoding="utf-8")
        elif folder_val:
            md_path = self.md_base_path / f"{folder_val}.md"
            md_content = md_path.read_text(encoding="utf-8")

        # 4. 填充最终模板
        fill_map = {
            "cof_name": cof_name,
            "BET_label": bet_label,
            "performance_label": her_label
        }
        
        final_prompt = self._fill_template(cleaned_cof_data, md_content, fill_map)
        return [final_prompt]

    def _fill_template(self, cleaned_data, md_text, fill_map):
        return render_reasoning_template(self.base_template, {
            **fill_map,
            "COF_data": json.dumps(cleaned_data, indent=2, ensure_ascii=False),
            "text": md_text,
        })


def main():
    parser = argparse.ArgumentParser(description="Build multi-node reasoning prompt queries")
    parser.add_argument("--root", type=Path, help="Repository root; defaults to CKC_EVO_ROOT or script location")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--markdown-file", type=Path)
    parser.add_argument("--markdown-dir", type=Path, help="Directory of <folder>.md files for a batch")
    parser.add_argument("--template", type=Path, required=True, help="Your reasoning template file")
    parser.add_argument("--output", type=Path, required=True, help="Private JSONL output")
    options = parser.parse_args()
    repo = root_path(options.root)
    example = repo / "examples/real_literature/nat_commun_2024_50839_3"
    source = absolute_path(options.input or example / "global_best_record.jsonl", repo)
    output = absolute_path(options.output, repo)
    md_file = None if options.markdown_dir is not None else absolute_path(options.markdown_file or example / "article.md", repo)
    md_dir = absolute_path(options.markdown_dir, repo) if options.markdown_dir else None
    template = absolute_path(options.template, repo)
    if source == output:
        parser.error("Input and output must differ")
    if template == output:
        parser.error("Template and output must differ")
    try:
        generator = COFPromptGenerator(template, md_dir, md_file)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with source.open(encoding="utf-8") as reader, output.open("w", encoding="utf-8") as writer:
        for line in reader:
            if not line.strip():
                continue
            record = json.loads(line)
            if md_file == (example / "article.md").resolve() and record.get("meta_data", {}).get("doi") != "10.1038/s41467-024-50839-3":
                parser.error("Default example Markdown belongs to a different DOI; pass --markdown-file or --markdown-dir")
            for query in generator.generate_prompts_from_item(record):
                writer.write(json.dumps({"query": query, "original_data": record}, ensure_ascii=False) + "\n")
                count += 1
    print(f"Wrote {count} prompt queries to {output}")


if __name__ == "__main__":
    main()

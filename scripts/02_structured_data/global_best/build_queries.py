import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from public_prompt_io import run

PROMPT = """
        **任务描述**：

    请根据以下步骤处理文献内容，提取相关光催化析氢COF（共价有机框架）材料的信息：

    ---

    **步骤 1：判断是否为光催化析氢COF相关文献**

    请分析输入的文献，判断它是否涉及光催化析氢COF。光催化析氢COF文献通常会提到COF材料的合成和其光催化析氢性能。如果文献描述中明确提到光催化析氢反应和COF材料的合成过程，请返回“yes”；否则，返回“no”。

    ---

    **步骤 2：判断单体是否含有氨基（-NH2）或醛基（-CHO）**

    如果文献涉及光催化析氢COF，请继续判断合成COF所用的单体是否含有氨基（-NH2）或醛基（-CHO）基团。请从文献中提取单体信息，并判断其中是否包含这些基团。如果包含，请返回“yes”，否则返回“no”。

    ---

    **步骤 3：提取性能最优的COF信息**

    如果文献涉及光催化析氢COF且单体含有氨基或醛基，请从文献中提取性能最优的COF相关信息。性能最优的COF应为光催化析氢速率（HER）最高的材料。请提取并输出以下信息：

    * 单体信息（包括monomer.A、monomer.B、monomer.C）
    * 合成条件（催化剂、溶剂、温度、时间）
    * 光催化析氢反应条件（包括催化剂、溶剂、牺牲剂、HER、照射条件）

    ---

    **步骤 4：结果确认**

    请再次检查提取出的性能最优COF的相关信息是否符合以下条件：

    1. **COF材料**应为光催化析氢速率最高的材料（HER最大）。
    2. **合成条件**（催化剂、溶剂、温度、时间）应与文献中的描述一致。
    3. **光催化析氢反应条件**必须包括催化剂、溶剂、牺牲剂、HER、照射条件等所有相关细节。

    如果以上信息都正确，请返回提取结果；如果发现错误或遗漏，请进行修正。

    ---
    # 特别提醒：

    1. 判断该文献是否涉及光催化析氢COF。若是，请进入步骤2；若否，返回"不是光催化析氢COF相关文献"。
    2. 判断该文献中合成的COF单体是否含有氨基或醛基。若包含，继续到步骤3；若不包含，返回"不含氨基或醛基"。
    3. 提取性能最优的COF信息，光催化析氢速率最高的COF应为目标材料。请提取并按照指定格式输出相关信息。
    4. 确认提取的结果是否符合条件，若正确则返回最终结果，若有错误或遗漏，请修正并重新提取。

    请确保每一步都严格按照要求执行。
    
    严格按照以下格式用英文输出：
    <step1>[yes/no]</step1>
    <step2>[yes/no]</step2>
    <step3>
    {
        "photocatalyst": {"value": "Tet-COF"},
        "monomer": {
            "monomer.A": {"value": "1,2,4,5-Tetrakis-(4-formylphenyl)benzene"},
            "monomer.B": {"value": "4',5'-bis(4-aminophenyl)-[1,1':2',1''-terphenyl]-4,4''-diamine"},
            "monomer.C": {"value": "-"}
        },
        "synthesis_condition": {
            "catalyst": {"value": "6 M Acetic acid"},
            "type_of_reaction": {"value": "Schiff-base condensation"},
            "solvent": {"value": "o-1,2-Dichlorobenzene, n-Butanol"},
            "time": {"value": "3 d"},
            "temperature": {"value": "120 °C"},
            "atmosphere": {"value": "Vacuum"}
        },
        "structural_characterization": {
            "color": {"value": "-"},
            "BET": {"value": "1211 m²/g"},
            "degree_of_crystallinity": {"value": "crystalline"},
            "microstructure": {"value": "mesoporous materials"},
            "morphology": {"value": "crystalline nanosheets"},
            "band_gap": {"value": "2.56 eV"}
        },
        "photocatalytic_hydrogen_evolution": {
            "reaction_type": {"value": "Hydrogen Evolution"},
            "cocatalyst": {"value": "3 wt% Pt"},
            "solvent": {"value": "0.1 M Ascorbic acid aqueous solution"},
            "sacrificial_agent": {"value": "0.1 M Ascorbic acid"},
            "HER": {"value": "18.2 mmol g⁻¹ h⁻¹"},
            "irradiation_condition": {"value": "350 W Xe lamp (λ > 420 nm)"}
        }
    }
    </step3>
    ---
    输入文献：


    """

def transform(record, article):
    metadata = record.get("meta_data", record)
    return {"query": (PROMPT + "\n" + article).strip(), "doi": metadata.get("doi"), "folder": metadata.get("folder"), "file_name": metadata.get("file_name")}

if __name__ == "__main__":
    run(transform, "global_best_record.jsonl")

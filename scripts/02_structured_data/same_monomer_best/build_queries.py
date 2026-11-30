import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from public_prompt_io import run

PROMPT = """
你是一名专注于共价有机框架COF领域的化学材料专家，请逐步完成以下任务。

解析文献，识别并提取所有研究的 COF 体系。对于每一个独立的单体组合，必须通过寻优逻辑锁定其性能表现最强的实验实例，并记录完整的结构基因、合成工艺、活化方式及催化参数。
---
### **第一部分：三步走执行逻辑（核心约束）**

#### **步骤 1：文献筛选**

* **目标**：判断文献是否涉及 **COF 合成**。若文献不相关，则跳过后续步骤。
* **执行逻辑**：

  * 若文献明确涉及 **COF 合成**，则继续执行后续步骤，返回 `yes`。
  * 否则，返回 <step1>no</step1><step2><step2_inventory>[]</step2_inventory></step2><step3_data>[]</step3_data>。


#### **步骤 2：识别所有单体组合**

* **目标**：穷举文献中研究的所有独立 COF 体系，防止遗漏。识别文献中研究的所有COF材料对应的起始单体组合。
* **执行逻辑**：

    * 遍历全文，识别出所有不同的起始单体组合（如：单体 A+B, 单体 A+C, 单体 D+E）。
    * 排重原则：即便同一个单体组合在不同溶剂或温度下做了多次平行实验，在这一步也仅视作一个单体组合条目。
    * 识别出所有起始单体组合清单。每一个独立的组合在最终 JSON 中对应一个独立的对象（Object）。

#### **步骤 3：单体组合内部寻优与深度提取**

* **目标**：针对步骤 2 识别出的每个 ID，即每一个单体组合，提取其性能压倒性的最优状态。
* **执行逻辑**：
  * 比对分析：对于**同一个单体组合**，对比其在不同合成条件（溶剂、催化剂、时间、活化方式）以及合成后改性（剥离、负载、敏化）下的所有性能数据。
  * **性能锚定：仅提取该组合下速率值（Rate）最高的那个实例。**
    * **参数绑定**：提取与该最高速率严丝合缝的实验参数（包括当时所用的特定测试条件和具体的改性手段）。
  * 按照最终定义的扁平化 JSON 格式输出。

**合成后改性追踪**

* **目标**：若 **COF 催化剂**经过后期 **改性**（如先氧化后还原、单原子负载、敏化等），则记录改性过程及其对性能的影响。
* **执行逻辑**：

  * 若文献明确提到 **材料经过后期改性且改性导致性能提升**，则提取改性信息。
  * 若无后改性信息，则跳过该步骤，对应字段为`-`。

##### **化学语义精确性检查**

* **目标**：确保文献中提取的 **官能团**、**取代基**、**数值**等符合 **化学语义**，并且有明确单位。
* **执行逻辑**：

  * 确保所有 **官能团**、**取代基** 等信息符合标准化命名（如 `amine`、`aldehyde`）。
  * 所有数值必须带单位，例如：`120 °C`，`2.1 eV`，不允许使用定性描述（如 "excellent performance"）。
---
### **第二部分：字段提取规范（**

#### **A. 单体信息 (monomer)**

1. **name**：优先提取 **IUPAC 全称**，若文献没有提供全称，使用缩写（如 TFB），**严禁同时出现全称与简称**。例如：
   * 优先提取全称：`4,4',4'',4'''-(pyrene-1,3,6,8-tetrayl)trianiline`
   * 若文献中没有全称，则提取简称，如：`TFB`
   * 对于二元组分 COF，`monomer_C` 填写 `"-"`。

2. **functional_group (官能团类型)**：记录参与成键的官能团。

   * 示例：`amine`、`aldehyde`。

3. **role (角色)**：记录单体在 COF 骨架中的角色。

   * 选值：`"Node"` 或 `"Linker"`。

4. **electronic_property (电子性质)**：记录单体电子性质。

   * 选值：`"Donor"`、`"Acceptor"` 或 `"Neutral"`。

5. **symmetry (对称性)**：记录分子对称性。

   * 示例：`D2h`、`C2`。

6. **substituents (取代基)**：仅仅记录修饰基团，若无取代基，则填 `"None"`。

   * 示例：`"None"` 或 `-CF3`、`-CN`、`-F`。

#### **B. COF 合成条件 (synthesis_condition)**

1. **linkage_type (连接类型)**：记录COF具体的化学键名称，如 Imine、Keto-enamine、Vinylene。

2. **catalyst (催化剂)**：记录合成过程中使用的催化剂的浓度与化学式/名称。

   * 示例：`6 M Acetic acid`，若无催化剂，填 `"None"`。

3. **solvent (溶剂)**：记录合成过程中使用的溶剂种类及体积比。

   * 示例：`o-DCB/n-BuOH (1:1, v/v)`。

4. **time (反应时间)**：合成过程中反应时间，小于 24 小时使用 **h**，大于等于 24 小时使用 **d**。

   * 示例：`3 d`、`72 h`。

5. **temperature (反应温度)**：记录合成过程中的反应温度，单位为 **°C**。

   * 示例：`120 °C`，若为常温，填 `RT`。

6. **atmosphere (反应气氛)**：记录合成过程中的反应气氛。

   * 示例：`Vacuum`、`Ar`、`N2`。

7. **activation_method (活化方法)**：记录COF合成后的活化方法。

   * 示例：`Supercritical CO2 drying`。

8. **conjugation_degree (共轭度)**：记录合成的COF的共轭度。

   * 选值：`"Fully conjugated"`、`"Cross-conjugated"`、`"Non-conjugated"`。

#### **C. 后合成改性 (post_synthetic_modification)**

* **modification_type (改性类型)**：记录改性类型。

  * 示例：`Exfoliation and Metal Loading`。

* **modification_details (改性细节)**：记录改性过程的具体细节。

  * 示例：`Chemical exfoliation into few-layer nanosheets; coordination with single-atom Ni`。

#### **D. 结构表征 (structural_characterization)**

1. **BET_surface_area (比表面积)**：必须带单位 **m²/g**。若文献提供理论与实验值，优先提取实验值。

   * 示例：`2150 m²/g`。

2. **pore_size (孔径)**：单位为 **nm**。

   * 示例：`2.8 nm`。

3. **stacking_mode (堆积模式)**：记录层间排列方式。

   * 示例：`AA stacking`、`AB stacking`。

4. **degree_of_crystallinity (结晶度)**：选值：`crystalline`、`semi-crystalline`、`amorphous`。

5. **band_gap (带隙)**：格式为 **float**，单位为 **eV**。

   * 示例：`2.15 eV`。

6. **valence_band (VB) (价带位置)**：必须注明参考电极。

   * 示例：`1.25 V vs. NHE`。

7. **conduction_band (CB) (导带位置)**：参考电极需与 **valence_band** 一致。

   * 示例：`-0.90 V vs. NHE`。

8. **morphology (形态)**：格式为 **string**。

   * 示例：`nanosheets`。

#### **E. 催化性能 (catalytic_performance)**
需要提取在前面合成条件、结构表征参数下对应的COF的功能测试反应相关信息，若测试了多种反应，则需要以列表形式提取所有反应。

1. **reaction_type (反应类型)**：明确反应路径，如 Photocatalytic Hydrogen Evolution（光催化析氢）。

2. **test_conditions (测试条件)**：

   * **light_source (光源)**：若是光催化反应，则需要提取测试过程中光源的功率和波长范围。

     * 示例：`300 W Xe lamp (λ > 420 nm)`。
   * **sacrificial_agent (牺牲剂)**：若使用了牺牲剂，记录牺牲剂种类与浓度。

     * 示例：`10 vol% TEOA`。
   * **cocatalyst (助催化剂)**：若使用了助催化剂，记录助催化剂负载量与负载方式。

     * 示例：`3 wt% Pt`。
   * **solvent (溶剂)**：

     * 示例：`H2O`。

3. **optimal_reaction (最优反应)**：记录与reaction_type对应的最优反应信息

   * **rate (速率)**：格式为 **float**，若属于析氢或者析氧反应，则速率单位为 **μmol g⁻¹ h⁻¹**。

     * 示例：`45.8 μmol g⁻¹ h⁻¹`。
   * **AQY (光量子产率)**：单位为 **%**，附带波长。

     * 示例：`5.2% at 420 nm`。
   * **stability_time (稳定性时间)**：单位为 **h**。

     * 示例：`24 h`。

---
#### 输出格式
请根据【输入文献】内容，严格参考以下示例数据模式（Schema）格式提取数据。
* 执行规则：
    1. 客观性： 仅提取定量参数与实验事实，剔除所有背景介绍与修饰性定性词。
    2. 完整性： 若文献中某项数据缺失，对应 JSON 字段请填写 "N/A"。
    3. 单体追溯： **必须提供单体的IUPAC全名**，并准确识别其在框架中的角色（Node 或 Linker）。
    4. 格式一致性： 严禁修改 JSON 键名（Key）。
---
<step1>[yes/no]</step1>
<step2>
<step2_inventory>
[
  {
    "id": 1,
    "cof_name": "",
    "monomer_set": ["Monomer A Full Name", "Monomer B Full Name"],
    "linkage": "Imine"
  },
  {
    "id": 2,
    ......
  }
]
</step2_inventory>

</step2>

<step3>

[
  {
    "id": 1,
    "cof_name": "",
    "monomer": {
      "monomer_A": {
        "name": "4,4',4'',4'''-(pyrene-1,3,6,8-tetrayl)trianiline",
        "functional_group": "amine",
        "role": "Node",
        "electronic_property": "Donor",
        "symmetry": "D2h",
        "substituents": "None"
      },
      "monomer_B": {
        "name": "2,5-bis(trifluoromethyl)terephthalaldehyde",
        "functional_group": "aldehyde",
        "role": "Linker",
        "electronic_property": "Acceptor",
        "symmetry": "C2",
        "substituents": "trifluoromethyl groups (-CF3)"
      },
      "monomer_C": {
        "name": "-",
        "functional_group": "-",
        "role": "-",
        "electronic_property": "-",
        "symmetry": "-",
        "substituents": "-"
      }
    },
    "synthesis_condition": {
      "linkage_type": "Imine linkage",
      "catalyst": "6 M Acetic acid",
      "solvent": "o-DCB/n-BuOH (1:1, v/v)",
      "time": "3 d",
      "temperature": "120 °C",
      "atmosphere": "Vacuum",
      "activation_method": "Supercritical CO2 drying",
      "conjugation_degree": "Fully conjugated"

    },
     "post_synthetic_modification": {       //若对材料进行了改性，则需要填写该字段，否则字段值为空
          "modification_type": "Exfoliation and Metal Loading",  
          "modification_details": "Chemical exfoliation into few-layer nanosheets; coordination with single-atom Ni"
     },
    "structural_characterization": {  
      "BET_surface_area": "2150 m²/g",
      "pore_size": "2.8 nm",
      "stacking_mode": "AA stacking",
      "degree_of_crystallinity": "crystalline",
      "band_gap": "2.15 eV",
      "valence_band": "",
      "conduction_band": "",
      "morphology": "nanosheets"
    },
    "catalytic_performance": [
        {
            "reaction_type": "Photocatalytic Hydrogen Evolution",
            "test_conditions": {
                "light_source": "300 W Xe lamp (λ > 420 nm)",
                "sacrificial_agent": "10 vol% TEOA",
                "cocatalyst": "3 wt% Pt",
                "solvent": "H2O"
            },
            "optimal_reaction": {
                "rate": "45.8 μmol g⁻¹ h⁻¹",
                "AQY": "5.2% at 420 nm",
                "stability_time": "24 h"
            }
        },
        {
            // 记录第二种类型的反应及其条件、性能参数。
        }
    ]
  }
]
</step3>

---
【输入文献】


"""

def transform(record, article):
    result = dict(record)
    result["query"] = PROMPT + article
    return result

if __name__ == "__main__":
    run(transform, "paper_input.jsonl")

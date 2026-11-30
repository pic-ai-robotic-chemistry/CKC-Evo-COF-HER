# V24 complete rules used for Top-k screening

This report lists every non-zero rule used by the current V24 execution. Registered zero-weight rules are not described as active rules.

## 1. Eligibility gate

`HER_ML_gate != low`: retain medium/high predictions from the frozen XGBoost
HER classifier for mechanism review, not labels from the upstream expert LLM.

## 2. Mechanism gate aggregation

For each mechanism, sum weights of matched rules and divide by the literature 95th-percentile absolute score. Clip the result to [-1, 1].

### Framework Formation (7 active rules)

Pass condition: normalized support `> 0.0`.

- `M001` [expert_mechanism_reference], weight `0.91844364`: monomer.A 为醛基单体、monomer.B 为氨基单体，满足 imine COF 缩合的官能团互补。
- `BG004` [expert_mechanism_reference], weight `0.38589468`: fluorene/carbazole/pyrene/triphenylamine/TPE 等强给体提供电子补偿。
- `C005` [expert_mechanism_reference], weight `0.29543313`: 芘、三联苯、卟啉/酞菁、吩嗪或 RDKit 大芳香面等平面 π 堆积代理，有利于层间取向和衍射有序。
- `M009` [expert_mechanism_reference], weight `0.14580305`: 四苯基苯/四芳基苯芳胺节点具备高对称多连接几何和刚性多苯骨架，是规则 COF 网络扩展的强正向单体代理。
- `C006` [expert_mechanism_reference], weight `0.14580305`: 刚性三联苯/多苯芳胺节点具备高对称连接和较低构象自由度，有利于提升结晶有序性和拓扑匹配的准确度。
- `M008` [expert_mechanism_reference], weight `0.055978512`: 醛基端与氨基端均为多连接刚性节点，二者协同提供双高连接度的拓扑连接性，有利于形成周期网络而非低维聚合物。
- `C003` [expert_mechanism_reference], weight `0.055978512`: 高连接度、刚性芳香面和对称性有利于降低拓扑无序。

### Light Harvesting (11 active rules)

Pass condition: normalized support `>= 0.0`.

- `DMR0004` [data_mined_ml_rule], weight `0.89055319`: overall_iupac_motif_aromatic_phenyl_count <= 0.5 AND A_B_compact_absdiff_logp > 3.4174 AND A_compact_hetero_fraction > 0.236111
- `DMR0012` [data_mined_ml_rule], weight `0.89055319`: overall_iupac_motif_aromatic_phenyl_count <= 0.5 AND overall_range_rdkit_logp > 3.4174 AND A_compact_hetero_fraction > 0.236111
- `DMR0018` [data_mined_ml_rule], weight `0.89055319`: overall_iupac_motif_aromatic_phenyl_count <= 0.5 AND A_B_absdiff_logp > 3.4174 AND A_compact_hetero_fraction > 0.236111
- `DMR0007` [data_mined_ml_rule], weight `0.50449432`: overall_iupac_motif_aromatic_phenyl_count > 0.5 AND A_compact_tritopic > 0.5 AND B_compact_hetero_fraction <= 0.300905
- `BG102` [expert_mechanism_reference], weight `-0.23732593`: 给体（咔唑/芘）过密堆积或受体（BT）过强聚集，均可能导致过窄带隙或复合风险。
- `DMR0209` [data_mined_ml_rule], weight `0.060111452`: A_B_compact_mean_aromatic_atom_fraction > 0.625146 AND A_B_compact_total_donor_score > 0.5 AND A_B_mean_ring_count > 3.25
- `DMR0215` [data_mined_ml_rule], weight `0.060111452`: A_B_compact_mean_aromatic_atom_fraction > 0.625146 AND A_B_compact_total_donor_score > 0.5 AND overall_mean_rdkit_ring_count > 3.25
- `DMR0222` [data_mined_ml_rule], weight `0.060111452`: A_B_compact_mean_rigidity_index > 0.625146 AND A_B_compact_total_donor_score > 0.5 AND A_B_mean_ring_count > 3.25
- `DMR0228` [data_mined_ml_rule], weight `0.060111452`: A_B_compact_mean_rigidity_index > 0.625146 AND A_B_compact_total_donor_score > 0.5 AND overall_mean_rdkit_ring_count > 3.25
- `DMR0234` [data_mined_ml_rule], weight `0.060111452`: A_B_compact_mean_aromatic_atom_fraction > 0.625146 AND A_B_compact_total_donor_score > 0.5 AND overall_sum_rdkit_ring_count > 6.5
- `DMR0240` [data_mined_ml_rule], weight `0.060111452`: A_B_compact_mean_rigidity_index > 0.625146 AND A_B_compact_total_donor_score > 0.5 AND overall_sum_rdkit_ring_count > 6.5

### Charge Transport & Separation (7 active rules)

Pass condition: normalized support `> 0.0`.

- `DMR0243` [data_mined_ml_rule], weight `0.24455945`: overall_iupac_motif_sub_halogen_count <= 0.5 AND A_rdkit_rotatable_bonds > 2.5 AND A_B_ratio_rotatable_bonds <= 1.41667
- `DMR0250` [data_mined_ml_rule], weight `0.24455945`: overall_iupac_motif_sub_halogen_count <= 0.5 AND A_compact_rotatable_bonds > 2.5 AND A_B_ratio_rotatable_bonds <= 1.41667
- `DMR0244` [data_mined_ml_rule], weight `0.21372661`: overall_iupac_motif_sub_halogen_count <= 0.5 AND A_rdkit_rotatable_bonds > 2.5 AND A_B_ratio_rotatable_bonds > 1.41667
- `DMR0251` [data_mined_ml_rule], weight `0.21372661`: overall_iupac_motif_sub_halogen_count <= 0.5 AND A_compact_rotatable_bonds > 2.5 AND A_B_ratio_rotatable_bonds > 1.41667
- `BG007` [expert_mechanism_reference], weight `0.13305286`: N/S/O 杂原子富集受体与给体配对，可微调 HOMO/LUMO 并增强可见光电荷转移。
- `EC002` [expert_mechanism_reference], weight `0.055611114`: Tier 2 - Core Family Member：单体组合含有 pyrene、TPE、quinoxaline、thiadiazole 等核心基元，可选择保留为核心电子家族成员。
- `BG101` [expert_mechanism_reference], weight `-0.01419607`: anthracenedione/quinone 或 selenadiazole 作为结构风险受体，提示复合或电子结构不确定性。

### Surface Reaction & Interface (18 active rules)

Pass condition: normalized support `> 0.0`.

- `DMR0165` [data_mined_ml_rule], weight `0.22443278`: overall_mean_rdkit_tpsa <= 50.51 AND A_compact_halogen_count > 3.5
- `DMR0179` [data_mined_ml_rule], weight `0.22443278`: overall_sum_rdkit_tpsa <= 101.02 AND A_compact_halogen_count > 3.5
- `DMR0171` [data_mined_ml_rule], weight `0.22443278`: A_B_mean_tpsa <= 50.51 AND A_compact_halogen_count > 3.5
- `DMR0185` [data_mined_ml_rule], weight `0.22443278`: A_B_compact_mean_tpsa <= 50.51 AND A_compact_halogen_count > 3.5
- `BET006` [expert_mechanism_reference], weight `0.14580305`: 刚低构象柔性，有利于构筑稳定孔道并促进拓扑匹配。可作为孔道保持和拓扑匹配的补充证据。
- `BET007` [expert_mechanism_reference], weight `0.055978512`: 双刚性节点均具多连接特征，有利于形成规则孔道和较高界面可达性，是 BET 保持的正向结构代理。
- `DMR0175` [data_mined_ml_rule], weight `0.019351013`: overall_mean_rdkit_tpsa > 50.51 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_absdiff_aromatic_atom_fraction <= 0.234314
- `DMR0181` [data_mined_ml_rule], weight `0.019351013`: overall_sum_rdkit_tpsa > 101.02 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_absdiff_aromatic_atom_fraction <= 0.234314
- `DMR0173` [data_mined_ml_rule], weight `0.019351013`: A_B_mean_tpsa > 50.51 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_absdiff_aromatic_atom_fraction <= 0.234314
- `DMR0188` [data_mined_ml_rule], weight `0.019351013`: A_B_compact_mean_tpsa > 50.51 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_conjugation_match > 0.765686
- `DMR0167` [data_mined_ml_rule], weight `0.019351013`: overall_mean_rdkit_tpsa > 50.51 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_absdiff_rigidity_index <= 0.234314
- `DMR0191` [data_mined_ml_rule], weight `0.019351013`: A_B_compact_mean_tpsa > 50.51 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_absdiff_rigidity_index <= 0.234314
- `DMR0193` [data_mined_ml_rule], weight `0.019351013`: A_B_mean_tpsa > 50.51 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_absdiff_rigidity_index <= 0.234314
- `DMR0196` [data_mined_ml_rule], weight `0.019351013`: A_B_mean_tpsa > 50.51 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_conjugation_match > 0.765686
- `DMR0198` [data_mined_ml_rule], weight `0.019351013`: overall_mean_rdkit_tpsa > 50.51 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_conjugation_match > 0.765686
- `DMR0199` [data_mined_ml_rule], weight `0.019351013`: overall_sum_rdkit_tpsa > 101.02 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_absdiff_rigidity_index <= 0.234314
- `DMR0202` [data_mined_ml_rule], weight `0.019351013`: overall_sum_rdkit_tpsa > 101.02 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_conjugation_match > 0.765686
- `DMR0189` [data_mined_ml_rule], weight `0.019351013`: A_B_compact_mean_tpsa > 50.51 AND overall_max_rdkit_rotatable_bonds > 2.5 AND A_B_compact_absdiff_aromatic_atom_fraction <= 0.234314

### Reaction Compatibility

Candidate reaction-condition inputs are unavailable; status is `not_evaluable`.

## 3. Ranking feature rules

Only non-zero terms below materially affect ranking.

| Mechanism | Feature | Formula | Weight |
|---|---|---|---:|
| Framework Formation | `reaction_site_match` | `value(A_B_compact_reaction_site_match)` | 0.56993296 |
| Framework Formation | `topicity_match` | `value(A_B_compact_topicity_match)` | 0.14606105 |
| Framework Formation | `both_tetratopic` | `min(value(A_compact_tetratopic), value(B_compact_tetratopic))` | 0.24190018 |
| Light Harvesting | `mean_molecular_weight_balance` | `-abs(mean_molecular_weight - 700)` | -0.00013116345 |
| Light Harvesting | `mean_logp_balance` | `-abs(mean_logp - 11)` | 0.095121658 |
| Charge Transport & Separation | `rigidity` | `value(A_B_compact_mean_rigidity_index)` | 6 |
| Charge Transport & Separation | `mean_aromatic_ring_count` | `value(A_B_mean_aromatic_rings)` | -0.057285954 |
| Charge Transport & Separation | `mean_hetero_fraction` | `value(A_B_compact_mean_hetero_fraction)` | 4.3213401 |
| Charge Transport & Separation | `mean_aromatic_ring_count_balance` | `-abs(mean_aromatic_ring_count - 8.5)` | -0.13680512 |
| Charge Transport & Separation | `rigidity_balance` | `-abs(rigidity - 0.86)` | 1.1409972 |
| Charge Transport & Separation | `mean_hetero_fraction_balance` | `-abs(mean_hetero_fraction - 0.13)` | -1.9838409 |
| Surface Reaction & Interface | `mean_tpsa` | `value(A_B_mean_tpsa)` | -0.0089754656 |
| Surface Reaction & Interface | `mean_rotatable_bonds` | `value(A_B_mean_rotatable_bonds)` | 0.096087122 |
| Surface Reaction & Interface | `mean_ring_count` | `value(A_B_mean_ring_count)` | -0.054977018 |
| Surface Reaction & Interface | `mean_heavy_atom_count` | `value(A_B_mean_heavy_atoms)` | -0.00032824301 |
| Surface Reaction & Interface | `mean_tpsa_balance` | `-abs(mean_tpsa - 105)` | 0.0035259514 |
| Surface Reaction & Interface | `mean_rotatable_bonds_balance` | `-abs(mean_rotatable_bonds - 8.5)` | 0.042307876 |
| Surface Reaction & Interface | `mean_ring_count_balance` | `-abs(mean_ring_count - 8.5)` | -0.072765475 |

## 4. Electronic pair rules

- `oxadiazole_fluorene_triphenylamine`: require acceptor:oxadiazole, donor:fluorene, donor:triphenylamine; bonus `4.0` (60% Light, 40% Charge).
- `btd_carbazole`: require acceptor:btd, donor:carbazole; bonus `2.5` (60% Light, 40% Charge).
- `btd_pyrene`: require acceptor:btd, donor:pyrene; bonus `2.0` (60% Light, 40% Charge).
- `btd_fluorene`: require acceptor:btd, donor:fluorene; bonus `3.5` (60% Light, 40% Charge).
- `btd_triphenylamine`: require acceptor:btd, donor:triphenylamine; bonus `3.0` (60% Light, 40% Charge).

## 5. Representative selection

At each selection step, subtract `1.5` for each previously selected candidate in the same electronic family, then select the highest score. 

## Source boundary

The 43 active gate rules contain data-mined structured-literature rules and expert-mechanism-reference rules. 

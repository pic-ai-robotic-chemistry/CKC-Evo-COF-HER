# Reproducible examples

We provide two published article examples for the extraction and reasoning
workflows. Each example directory contains the article text in Markdown, paper
metadata, a global-best record, and the best records for each monomer combination.
See the [API setup guide](../API_SETUP.md) for the commands. Save generated
queries and reasoning outputs under `data/private/`.

The two `article.md` files are automated PDF-to-Markdown conversions of the
published articles. The conversions change the layout and formatting and omit
figure images and supplementary files. Both article texts are shared under
[Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
See the original articles linked below for the published versions.

## 2024 example

Wei Zhao, Liang Luo, Muyu Cong, Xueyan Liu, Zhiyun Zhang, Mounib Bahri,
Boyu Li, Jing Yang, Miaojie Yu, Lunjie Liu, Yu Xia, Nigel D. Browning,
Wei-Hong Zhu, Weiwei Zhang, and Andrew I. Cooper.
*Nanoscale covalent organic frameworks for enhanced photocatalytic hydrogen production*.
Nature Communications **15**, 6482 (2024).
[doi:10.1038/s41467-024-50839-3](https://doi.org/10.1038/s41467-024-50839-3).
© The Author(s) 2024.

[Markdown version](real_literature/nat_commun_2024_50839_3/article.md) ·
[Example files](real_literature/nat_commun_2024_50839_3/)

The extraction example runner uses this article by default. It also supplies
the default inputs for the reasoning scripts when you pass your own template.

## 2023 example

Yan Yang, Xiaoyu Chu, Hong-Yu Zhang, Rui Zhang, Yu-Han Liu, Feng-Ming Zhang,
Meng Lu, Zhao-Di Yang, and Ya-Qian Lan.
*Engineering β-ketoamine covalent organic frameworks for photocatalytic overall water splitting*.
Nature Communications **14**, 593 (2023).
[doi:10.1038/s41467-023-36338-x](https://doi.org/10.1038/s41467-023-36338-x).
© The Author(s) 2023.

[Markdown version](real_literature/nat_commun_2023_36338_x/article.md) ·
[Example files](real_literature/nat_commun_2023_36338_x/)

The literature screening script uses this example by default. You can also
use it with your own multi-node template to exercise all four reasoning stages.

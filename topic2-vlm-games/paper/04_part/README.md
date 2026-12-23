# G36 · 任务 04　第六版

**独立阅读**可直接打开 main.pdf 或 Role04_CN_v6.docx。两份稿件均包括三页正文及两页附录。中文稿保留英文图，表格与段落可编辑。文件是全组报告的实验部分，独立预览的标题、摘要和结论供合稿时取用。

## 合入 ICLR 2025 工程

1. 将 role04_en.tex、transfer04.tex、discussion04.tex、appendix04.tex、checks04.tex 和 figures 目录拷入总工程。主文件需要 graphicx、booktabs、amsmath 和 hyperref。将 references04.bib 合并到总库，或在总稿的 bibliography 列表中加上 references04。
2. 方法部分之后写 \input{role04_en}，它会载入迁移分析和讨论。可将 discussion04.tex 的最后一节并入组内结论，将 abstract04.tex 的核心结论写入总摘要。
3. 在总稿的 \appendix 之后写 \input{appendix04}。其中会载入 checks04.tex。预览主文件中的计数器、页眉和 RoleFourPreview 宏只用于独立稿，不需要带入总稿。图表编号和引用会自动更新。
4. 如篇幅不足，可先删减附录 B 的重复主成绩图或将验证曲线的说明合入训练章节。保留域内外主表、分任务得失、尺寸和动作检验、重排对照及附录样例。按课程要求控制全组篇幅。本包不含权重和全组训练工程。

四个模板文件来自课程发放的 iclr2025.zip，未修改。使用 TeX Live 的 pdfLaTeX 或在 Overleaf 选择 main.tex。预制图表已经附上。解压后在该目录运行以下命令。

    pdflatex -interaction=nonstopmode -halt-on-error main.tex
    bibtex main
    pdflatex -interaction=nonstopmode -halt-on-error main.tex
    pdflatex -interaction=nonstopmode -halt-on-error main.tex
    pdflatex -interaction=nonstopmode -halt-on-error main.tex

## 离线复核

使用 Python 3.10 及以上版本。前三步不带参数时只需要标准库。绘图依赖 matplotlib、numpy 和 Pillow，生成中文稿需要 python-docx。脚本会重写相应的派生文件，建议在新解压的副本运行。表格文本和论述针对本次结果写定，替换实验后须重新核对。

    python verify04.py
    python transfer.py
    python joint04.py
    python -m pip install "matplotlib>=3.6" numpy Pillow python-docx
    python plot04.py
    python word04.py

- verify04.py 读取 evidence 下未改动的 full.zip，校验内部 209 份文件、两个完成记录、有效解码参数及全部 1,507 对预测和官方判分。复核棋盘配对抽样、迷宫选项长度、转弯算式、坐标数值和 A 至 F 的记录。程序针对本次冻结的数据和模型设计，检查条件不满足时会报错。
- transfer.py 读取归档预测和附带的 grid_metadata.csv。可选运行 python transfer.py "项目目录/topic2-vlm-games/test_data" 从课程原图重新生成元数据及 G、H 原图。此模式需要 numpy 和 Pillow。它校验测试清单和 500 张图的哈希，用食物格宽恢复网格尺寸，在避开中心线的位置读取颜色，再用 300 道位置和长度题的标准答案核对。颜色读取只用于评测后的诊断，未提供给模型。
- joint04.py 以图像路径配对同一张迷宫上的选路和转弯题，逐项核对官方记录 UID，生成 maze_joint.csv。另从 100 道动作题统计固定选项的命中数，生成 action_reference.csv。固定选项来自事后观察，只用于说明标签分布的影响，不纳入正式模型排名。
- plot04.py 在 figures 下输出 9 对 PDF 与 360 dpi PNG。优先使用 Times New Roman，缺失时使用 DejaVu Serif。word04.py 会覆盖同名 Word，已经手改过的文件请另存。

## 图表与证据

| 论文位置 | 文件名或数据来源 | 复核内容 |
| --- | --- | --- |
| 表 1 | scores.csv、changes.csv、bootstrap.csv、pairs.csv | 逐题严格判分。域内均分等权平均两个游戏，总体成绩按题加权 |
| 图 1 trajectory | validation.json、trajectory.csv | 03 的 main_sft/results/results.json 中的 validation 字段。第 0 步共用起点，测试集未参与最后四个候选的排名 |
| 图 2 paired | tasks.csv、pairs.csv | 五类题型的正确率、纠正和退步。答对题数净增等于纠正数减退步数 |
| 图 3 grid_action | by_size.csv、first_step.csv、action_counts.csv、action_reference.csv | 5、10、15 三档边长。动作选项 0 至 3 依次为越界、撞蛇身、吃到食物、无终止事件 |
| 表 2、图 4 length | shuffle.csv、pairs.csv、coordinate_check.csv | 组内交换答案。每个题型按棋盘边长分组，遍历含自身的所有配对求精确期望。蛇长误差按格计。原包 numeric.csv 的重排未按尺寸分层，正文采用本版 shuffle.csv |
| 图 5、6 与表 3 | case_index.csv、cases/ | 八例的选择理由、候选数、UID、原图、原始回答和判分。A 至 F 的原始筛选表保留在 cases.csv 和 selection.csv。G 为 80 例两版均错且误差缩小中的首例，H 为首步越界且由对变错的唯一一例 |
| 图 7 performance | tasks.csv、maze_check.csv、maze_joint.csv、extraction.csv | 域内错误分布、最短选项线索、方向变化数和提取失败 |
| 表 4 | by_size.csv、contrast_ci.csv | 题型编码 0 至 4 依次为蛇头、食物、长度、动作、最短距离，01 与 234 是两组。请按文本读取编码，grid 为 0 表示所有边长。先在每个题型内配对抽样，再求增量之差 |

除证据包和图片外，表中数据均在 data 目录。id_tasks 是本次域内子任务备用图。supervision 沿用第三版的 historical_supervision.csv，展示历史监督方案，只作参考，不属于本次模型的对照实验。本版沿用第五版图形与同一批评测数据，改写结果分析、讨论和个案解释，另补充了同图配对及固定选项对照。

## 复现与范围

- 原始作业为 core-20261222-210024-9462d，Slurm 21511。证据包 SHA-256 为 f0489ff4924427fb119958ceedaee44f707691d2e5fa4fd902168d3617d929ec。原包封装时间早于 SUCCESS.json 的写入，可检查 base、final 的 completion.json 以及 job-21511.log。原始输出在各模型 games 下，官方逐题判分在 evaluation 下各游戏的 samples.jsonl。实际采样参数以 effective-sampling.json 为准。
- 本次正确数为 347 与 946，另一次历史记录为 344 与 945。相差的正确数不能用来推断具体改变了多少条预测。最后一轮续训前的模型在 Snake 上已达到 33.60%，选模规则与训练设置见仓库 topic2-vlm-games/training/main_sft/README.md。早期开发已接触测试结果。
- 本版新增内容都来自同一次模型运行的事后分析。重排保持输出和题目分布，无法模拟真正遮挡图像后模型会怎么回答。个案解释行为，不能揭示模型内部的具体推理步骤。文末补充坐标的对照实验是后续建议，尚未执行。
- 如需重新推理，按内层归档 code/README.md 准备课程环境、测试集和两份完整权重。在原服务器 /home/g36/prml-pj/04_work/new_evaluation 下依次执行 python3 run04.py check、python3 run04.py submit、python3 run04.py status。第二条会提交新的 GPU 作业，校验现有结果无需执行。内层 code/plot04.py 是服务器原版，重绘本稿使用外层的同名脚本。
- 归档含课程测试样例和组内路径，仅供项目复核和课程提交。合稿上传到排版平台时只需 TeX、样式、参考文献和所用图的 PDF。

## 论文借鉴

- [Xie et al., Play to Generalize, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/file/1cdbce34681a3aaa0154b300706743d8-Paper-Conference.pdf) 的图 3 按类别讨论游戏训练后的迁移。本文将域外均分拆为定位和其余题型，两项研究的训练与迁移方向不同。
- [Zhang et al., Do Vision-Language Models Represent Space and How?, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/file/af2d9fb5bcee19ef2dfa70d843520c97-Paper-Conference.pdf) 在第 4 节围绕研究问题组织发现。本文参考相关空间问题的一致性分析，在附录 B 配对同图选路与转弯题。两题提示词彼此独立，没有把选路的答案提供给转弯题。
- [Linjie Li et al., Unfolding Spatial Cognition, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/96810b6d4752abe7bfb91f234c51e9e6-Abstract-Conference.html) 的表 1 和第 3.2 节比较有无视觉模拟条件。本文借鉴其对照思路，提出给定正确坐标后重测首步的后续实验。

图表使用本组记录及课程原始样例制作，以上论文提供写作与实验设计参考。

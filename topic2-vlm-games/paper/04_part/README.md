# G36 任务 04 ｜ 评测、分析与讨论 · 第三版

## 阅读及合稿

- Role04_CN_v3.docx 是中文可编辑稿。main.pdf 是英文独立预览。正文第 4 至 7 节与附录 A、B 仅为独立预览的编号。
- 英文工程入口为 main.tex。使用课程目录 iclr2025.zip 中的 ICLR 2025 样式，保留原始 sty 与 bst，预览页眉注明复旦课程项目。独立稿在摘要后从第 4 节开始，模板不代表会议录用。
- 小组合稿可将 role04_en.tex 和 figures 复制到总工程，在方法之后使用 \input{role04_en}。附录请在总稿的 \appendix 之后使用 \input{appendix04}。abstract04.tex 供整合摘要使用。采用 graphicx、booktabs 和 hyperref。总稿不定义 RoleFourPreview 时预览强制换页自动失效。按总稿章节安排合并结论即可。
- Word 和英文稿的图 1 至 6 依次为 trajectory、paired、performance、boards、supervision、length。正文与附录图表使用同一份数据。附录 A 的原始棋盘图位于 data 下的四个 PNG 文件。

## 编译与重绘

在含 main.tex 的目录执行以下命令。预制图已包含在压缩包中，直接编译不需要 Python。

    pdflatex -interaction=nonstopmode -halt-on-error main.tex
    pdflatex -interaction=nonstopmode -halt-on-error main.tex

需要修改图表时先运行以下命令，随后重新编译。脚本会更新 figures 下同名图与 data 下的三个派生表，不连接服务器，不运行模型。Word 使用内嵌图片，改图后需在 Word 中替换。

    python -m pip install "matplotlib>=3.6" numpy Pillow
    python plot04.py

## 结果来源与范围

- data/results.json、by_game.csv、summary.csv 来自 topic2-vlm-games/training/main_sft/results。验证集只用于最后一次检查点选择。data/trajectory.csv 为图 1 派生表。
- data/scores.csv、paired.csv、snake_tasks.csv、bootstrap.csv、diagnostics.csv 及逐题记录源自历史分析作业 18520。snake_pairs.csv 保留 Base 和 Balanced 的 500 对记录。changes.csv 与 permutation.csv 分别用于历史得失和重排分析。重排期望用全部预测与真值的笛卡尔积计算，不依赖抽样随机数。配对区间引用原分析导出的 bootstrap.csv。
- data/maze_format.csv 和案例图片取自课程测试集。cases.csv 保留原始回答与判分。l、r 分别是基座和 Balanced 的正确标记。可选脚本 prepare.py 仅在拥有原项目及原压缩包时用于重新提取，参数为仓库根目录。普通编译和绘图无需运行。
- 33.60% 是 Compact-400 的 Snake 测试准确率，31.80% 是 Balanced 的历史成绩。图 2、4、6 对比 Base 与 Balanced。图 5 对比历史 Reasoning 与 Answer-only。不能由这些图倒推出定版的分题型准确率。
- 5 页为任务 04 的独立稿。图 1 中每条线只有三个实际评测点。各历史变体没有共同的训练时间轴。

## 写作与制图参考

以下文献作为组织证据和图表的参考，本文没有使用其评测数据。

1. Game-RL（ICLR 2026），图 4 展示训练规模变化，表 5 区分域内与域外，段末归纳主要发现。https://proceedings.iclr.cc/paper_files/paper/2026/file/3ad98e6306c5ed8a228b7240152f65af-Paper-Conference.pdf
2. Play to Generalize（ICLR 2026），图 3 按类别展示正负变化，第 6 页从观察结果讨论可能解释。https://proceedings.iclr.cc/paper_files/paper/2026/file/1cdbce34681a3aaa0154b300706743d8-Paper-Conference.pdf

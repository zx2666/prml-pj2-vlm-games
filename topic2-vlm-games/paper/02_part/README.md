# 02 分工论文部分（LaTeX，本地待上传）

本目录是 02 分工（迷宫数据 + 文献调研）的报告材料，英文正文。风格与 `paper/03_part/`、`paper/04_part/` 对齐。**本地准备好，尚未提交 git**；合稿由 04 完成。

## 文件

| 文件 | 内容 | 合稿位置 |
|---|---|---|
| `related_work_en.tex` | Related Work，3 段（网格游戏基准；感知/状态/规划拆解；本研究定位） | 主稿 §2（`\input{related_work_en}`） |
| `maze_data_en.tex` | Maze 数据构建与官方测试集验证，含 6 种题型表 | Methods §3 中 01 数据构建小节（3.1）之后、03 训练小节之前，作为一个 `\subsection` |
| `references02.bib` | 5 条 BibTeX：正文引用 4 条（`hu2026lmgame`、`zhang2026lost`、`cohen2026metbench`、`jin2026seeing`）+ 备选 1 条（`qin2025spear`，未引用，不会出现在参考文献中） | 合并进总 `.bib`，或在总稿 `\bibliography{...}` 里加上 `references02` |
| `main.tex` | 独立预览主文件（仅本地预览，展示 Related Work §2 与 Maze §3.2） | **不要**复制进总稿 |
| `README.md` | 本说明 | — |

## 合稿方式（给 04）

1. 主稿需要 `booktabs`；`natbib` 由 `iclr2025_conference.sty` 自带加载，02 正文的 `\citet`/`\citep` 可直接用。
2. 在 §2 放 `\input{related_work_en}`。它自带 `\section{Related Work}`，不要在外面再加 `\section`。
3. 在 Methods §3 中，01 的 Sokoban/数据构建小节之后、03 的 `\input{role03_en}` 之前放 `\input{maze_data_en}`。它自带 `\subsection{...}`，不要手动编号，正文会自动重排（01 数据小节为 3.1 时，本节为 3.2，03 训练小节顺延为 3.3）。
4. 把 `references02.bib` 的 5 条并入总 bib，或在 `\bibliography{references04,references03,references02}` 里追加 `references02`。当前 04 的 `main.tex` 只写了 `\bibliography{references04}`，合稿时需要补上 02/03 两个 bib。
5. 本目录的 `main.tex` 只用于独立预览，不要带入总稿；其 `\setcounter` 页眉只模拟合稿编号。

## 冲突检查（对 01/03/04）

- **标签**：02 只定义 `r02:related`、`r02:maze`、`tab:r02-maze-questions`；03/04 使用 `r03:*`、`r04:*`，无重名。02 内部只引用自己的表标签，不引用别部标签。
- **引用键**：02 的 5 个键与 `references03.bib`（`bai2025qwen25vl`、`hu2022lora`）、`references04.bib`（`xie2026play`、`zhang2025comfort`、`li2026stare`）无重复。
- **章节归属**：02 只写 Related Work（§2）和 Maze 数据子节；训练方法归 03，评测/讨论/结论归 04，Koboban/评测协议等 01 内容未写入；正文没有重复 03/04 的实验数字或方法细节。
- **与 03 正文表述核对**：Related Work 定位段写 "keep the visual encoder and projector frozen during the final stage"，与 03 的 "Controlling the target format"（最终分支冻结视觉编码器/投影层，训练两个语言适配器）一致；前面对 "We adapt the vision encoder, multimodal projector and language model in these passes..." 的描述未被 02 重复。Maze 数据小节只写数据构建/校验，不写 03 的选项置换、等长干扰项等训练侧改写。
- **与 04 正文表述核对**：02 不写正式成绩数字（74.55/79.96/33.60 等），文献数字只来自 GridProbe/lmgame-Bench/MET-Bench 原文。

## 独立预览（已在本机验证）

本机用 TinyTeX（`C:\Users\Book14\.dsh-latex\toolchain\bin\windows`）的 `latexmk -xelatex` 编译通过；模板文件使用 `../04_part/` 的 `iclr2025_conference.sty`（未修改，依赖 `fancyhdr`、`natbib`、`eso-pic`）。PowerShell 示例：

```powershell
$bin = "C:\Users\Book14\.dsh-latex\toolchain\bin\windows"
$env:PATH = "$bin;$env:PATH"
$env:TEXINPUTS = "C:/Users/Book14/Desktop/PRML_PJ/topic2-vlm-games/paper/04_part;C:/Users/Book14/Desktop/PRML_PJ/topic2-vlm-games/paper/02_part;"
$env:BSTINPUTS = "C:/Users/Book14/Desktop/PRML_PJ/topic2-vlm-games/paper/04_part;"
$env:BIBINPUTS = "C:/Users/Book14/Desktop/PRML_PJ/topic2-vlm-games/paper/02_part;C:/Users/Book14/Desktop/PRML_PJ/topic2-vlm-games/paper/04_part;"
& "$bin\latexmk.exe" -xelatex -interaction=nonstopmode -halt-on-error -outdir="..\02_part\_build_test" main.tex
```

（TEXINPUTS 路径要用正斜杠，末尾 `;` 保留默认搜索路径；TinyTeX-1 已补装 `eso-pic`。）编译输出在 `02_part/_build_test/`，是本地临时目录，未提交。

## 正文写了什么

### Related Work

- 网格游戏作为多模态测试床：引 `hu2026lmgame`（无脚手架常常打不过随机、Sokoban 多个模型接近 0 分；单游戏 RL 有跨游戏与规划迁移正例）。
- 拆开感知/状态/规划：引 `zhang2026lost`（同盘图文对照；视觉税；只微调视觉模块 Sokoban 5.8→20.4、零样本迷宫 13.8→67.1；solver 数据训练无增益）、`cohen2026metbench`（Chess 文本/图像动作 91.6 vs 76.0；视觉推理而非纯感知；GRPO 跨模态不稳健）、`jin2026seeing`（感知–推理–模拟拆解，模拟裂缝最高 27 分）。
- 定位：3B Qwen2.5-VL-Instruct + LoRA、Sokoban/Maze 训练、Snake 零样本、官方 prompt 与严格答案评分、无外部感知脚手架；以及选项置换、等长路选干扰项、同盘路选/转弯配对控制和 same-board 分析。只做定位，不重复实验数字。

### Maze 数据构建与验证

- 课程 Java 生成器未播种，Python 复刻盘面构造、6 种题型模板、选项构造和绘图，使用种子 RNG。
- 9×9/11×11/13×13 各 300 盘 = 900 盘、5,400 题；每盘 6 题（表：Player position、Goal position、Path to goal、Number of turns、Available directions、Position after moving）；q4（TurnCount）按官方格式无 options 字段。
- 状态指纹：`state_guard.state_key` = sha256(`game:dims:所有格子值`)，命中官方 210 个测试状态或重复即重采样；最终 excluded=0、duplicate=3；种子 20251210。
- 按盘切分：810/90 盘 → 4,860/540 题，盘重叠 0。
- 官方 504 题（84 盘）校验：q1/q2/q5/q6 各 84 条确定性重算一致（q6 用官方方向）；q3 路径 84/84 合法且到终点；q4 转弯数 84/84 与参考路径一致；6 种题型静态题干与选项/答案标签逐字一致；渲染对比 84 张官方图，平均绝对像素误差 0.952/255，>8/255 的像素占 1.12%，差异只在字体抗锯齿和玩家圆盘边缘，格子像素一致。
- 文本网格诊断版：5,400 题同答案/同选项，不包含在最终训练混合里。

## 未写/不要写进报告的

- 02 的数据侧优化包（`maze-opt-short/shuffled/aux20`，`optimize.py`、`--supervision short`）没有用于最终 Compact-400 训练，正文不把它当作最终方法贡献。
- 03 的 Maze 数据强化（方向题选项置换、等长路选干扰项、最短距离/开放格计数、先列段长再算转弯）归 03 的 Methods，本部分不重复。
- H1/H2 实验结论未跑，不在正文声称；H2 的 text-grid 数据只作为已准备的诊断变体。
- 最终主模型数字以 `training/main_sft/results/summary.csv` 为准（04 正式表为 Compact-400 74.55/79.96/33.60，等权 62.64%，按题加权 62.77%）；02 原有 `docs/handoff.md` 里旧平衡版数字不要混用。

## 引用注意事项（04 核对）

- `hu2026lmgame` 的 ICLR 2026 录用状态、`cohen2026metbench` 的 ICML 2026 录用状态，文献笔记里已标“需 04 再核”，报告引用前以官方页面为准。
- BibTeX 键名：`zhang2026lost`、`hu2026lmgame`、`cohen2026metbench`、`jin2026seeing`、`qin2025spear`（前 4 个在正文中用到，`qin2025spear` 作为备选保留）。
- 会议/年份来自 `docs/lit_review_games.md` 的实际抓取核验；引用前可对照 arXiv 页确认。

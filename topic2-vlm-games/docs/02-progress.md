# 02 号分工进度（迷宫数据 + 文献调研）

> 更新：2026-12-10｜状态：**数据与文献两项已交付可用**；下一阶段等 03 的训练代码/服务器环境。

## 一、已完成

| 交付物 | 位置 | 验收方式 |
|---|---|---|
| Maze 生成器 Python 复刻（可播种、可复现） | `generators/maze_py/` | 同 seed 重跑，`data.json` 与 24 张图逐字节相同 |
| Maze 训练集 900 棋盘 / 5400 题（33 MB） | `my-data/maze-train/` | `state_guard.py` 实测 `overlap_rows: 0` |
| 训练/验证切分（按棋盘，防同图泄漏） | 同上 `train.json`(4860) / `val.json`(540) / `split-report.json` | 三尺寸各 1/3；同一棋盘 6 题必在同一侧 |
| 联调小样本 24 棋盘 / 144 题 | `my-data/maze-sample/` | 一次生成 <2 秒，pipeline 冒烟用 |
| 文本网格版（H2 配对）5400 条 | `my-data/maze-train/data_textgrid.json` | 与 `data.json` 同序，答案/选项逐条一致 |
| 官方测试集一致性校验 | `generators/maze_py/verify_official.py` | 504 题答案/路径/文本全通过；渲染差异仅字体抗锯齿 |
| 3 篇主选 + 2 篇备选文献 | `docs/lit_review_games.md`、`docs/refs_games.bib` | 标题/作者/年份逐字核对 arXiv 页面 |
| 相关工作草稿（给 04） | `docs/related_work.md` | 可直接改写成报告 §2 |
| 可检验训练假设（给 03） | `docs/hypothesis_03.md` | 含判据、等算力要求、统计功效说明 |

## 二、关键数字（写报告可直接用）

- 官方测试集：Sokoban 503 / **Maze 504** / Snake 500，合计 1507 条；Maze 为 84 棋盘 × 6 题。
- 复刻生成器 vs 官方 504 题：确定性答案 **336/336** 一致；qa3 路径自证 **84/84**；qa4 圈数自洽 **84/84**；静态文本**逐字一致**（六类各 84/84）；渲染平均 L1 误差 **0.95/255**，迷宫网格逐像素相同。
- 自建训练集与官方测试状态重叠 **0**（state_guard）。
- 生成成本：5400 题约 2 分钟（纯 CPU）；训练集 33 MB，不入库（`/my-data/` 已在 .gitignore）。

## 三、为什么值得看这几处代码

1. `generators/maze_py/mazegen.py`：迷宫生成（DFS 挖洞 + 三桶最远落点）、6 类题目模板、完整状态序列化。**和 Java 原版逐条对齐**，任意一处改动都会让 `verify_official.py` 失败，所以它同时是"数据正确性"的活文档。
2. `generators/split_by_state.py`（01 提供，跨游戏统一）：为什么按完整状态切分——同一张图的 6 道题如果被分到两侧，验证集指标会虚高。已在 Maze 上验证：810 棋盘 / 4860 题训练，90 棋盘 / 540 题验证，重叠 0。
3. `generators/maze_py/verify_official.py`：不依赖任何模型，只用官方 504 条测试数据反推"我们的生成器对不对"。任何人改了生成器，跑一遍这个脚本就能知道有没有破坏数据。

## 四、待办 / 依赖

- [ ] Snake 的训练数据与我无关（规则上 Snake 只能零样本评估；若要生成用于诊断的 Snake 数据，必须先和助教确认不违规）。
- [x] H2 的文本网格数据已生成：`gen.py --text-grid` → `data_textgrid.json`（5400 条，与图像版同序同答案）。
- [ ] 等 03 确定 H2 的训练侧用法：纯文本配对（忽略 image）还是图文配对（照常喂图），两版数据都已就绪。
- [ ] 等 01 的 Sokoban 数据/切分契约，确认两边 `state` 路径与 `image` 相对路径写法一致（目前的约定已对齐 `evaluation/infer.py` 的 `data_dir / sample["image"]`）。
- [ ] D4 需要我出"失败阶段分析"的图表脚本（按 TP/SP/SO × plot_level 拆分的 Δ 柱状图），等第一次评测结果。
- [ ] 报告 §2 需要 04 把 `docs/related_work.md` 的会议信息再核一次（ICLR/ICML 2026 录用状态）。

- [x] 本地验收脚本 `generators/maze_py/acceptance.py`（8 项 C1–C8，全过 5.7 s）+ 验收单 `docs/acceptance-02.md`。

## 五、如何复跑

```bash
cd generators/maze_py
python acceptance.py                           # 本地验收：8 项全过，5.7 秒（详见 docs/acceptance-02.md）
python gen.py   --output ../../my-data/maze-train --small 300 --medium 300 --large 300 --seed 20251210
python ../split_by_state.py ../../my-data/maze-train/data.json --val-fraction 0.1
python verify_official.py            # 约 40 秒，需要 numpy
python ../../generators/state_guard.py ../../my-data/maze-train/data.json
```

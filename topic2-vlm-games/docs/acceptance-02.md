# 02 本地验收单（Maze 数据管线）

> 目的：让任何人 clone 下来后，**不碰服务器、不看我的解释**，5 秒内自己判断"这份数据能不能用"。
> 一条命令：`python generators/maze_py/acceptance.py`（在 `topic2-vlm-games/` 下跑）。
> 当前状态：**8/8 通过**，全量耗时 5.7 s，`--quick` 抽 16 盘耗时 4.0 s。

## 1. 环境

| 需要 | 说明 |
|---|---|
| Python 3.12 | 仓库 `docs/environment.md` 的课程环境 |
| numpy、Pillow | `pip install -r requirements-generation.txt`；只用于渲染与像素比对 |
| 不需要 | Java、GPU、网络、服务器 |

本机（Windows）上我用的是 DSH 自带解释器 `C:\Users\Book14\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（已含 numpy/Pillow）。你用自己的 Python 只要能 `import numpy, PIL` 就行。

## 2. 一条命令 + 预期输出

```bash
cd topic2-vlm-games
python generators/maze_py/acceptance.py          # 全量
python generators/maze_py/acceptance.py --quick  # 抽 16 盘，4 秒
```

预期输出（最后两张表）：

```
[PASS] C1 数据规模与字段同构   5400 题 / 900 盘 / 每盘 6 题 / 13 字段 / 题型映射一致
[PASS] C2 图片尺寸与状态文件   900 张图尺寸全对（9/11/13 → 370/430/490 px），状态与图一致
[PASS] C3 切分无泄漏且覆盖完整  train 4860 题/810 盘，val 540 题/90 盘，重叠 0
[PASS] C4 与官方测试集排重    train/val 与官方 84 盘重叠 0
[PASS] C5 同种子逐字节可复现    24 盘 144 题 + 24 张图两次生成完全相同
[PASS] C6 用官方 504 条自证生成器 84 盘逐项重算通过；文本逐字一致；渲染平均误差 0.952/255
[PASS] C7 文本网格视图与图像版答案一致 5400 条答案/选项相同
[PASS] C8 交接文档齐备       6 份文档齐备，BibTeX 5 条，假设含判定标准

合计 8 项，通过 8 项，失败 0 项，耗时 5.7s
```

退出码 0 = 全过；任何一项 FAIL 打印原因并返回 1，可直接接 CI。

## 3. 八项各自证明什么

| 检查 | 证明的事 | FAIL 意味着 |
|---|---|---|
| C1 | 题量 5400/盘数 900、每盘恰好 6 题、13 个字段与官方逐字段同构、qa_type×qa_level 映射与官方一致 | 生成参数被改坏，或题型映射写错（我第一版就写错了） |
| C2 | 900 张图尺寸 = 12+30·n（370/430/490）、`states/*.json` 与图一一对应、玩家/终点确实落在 grid 里的对应符号上（player=2、goal=3） | 渲染或状态写出错位 |
| C3 | train/val 按**完整棋盘**切分，题目级不重叠、并集等于全集 | 有泄漏，验证集指标不可信 |
| C4 | train/val 与官方 84 盘**零重叠**（调 `state_guard.state_key`） | 违反课程规则，评测作废 |
| C5 | 同种子两次生成 data.json 与全部图片**逐字节相同**（sha256 一致） | 报告里"可复现"这句话不成立 |
| C6 | 用官方 504 条倒推：qa1/2/5/6 重算答案全对、qa3 路径合法、qa4 回合数与 qa3 路径自洽、六类题干静态文本**逐字一致**、渲染与官方图平均差 0.95/255 | 生成器与官方语义不一致，训练分布和评测分布对不上 |
| C7 | `data_textgrid.json` 5400 条的答案与选项与图像版逐条相同 | H2 的文本臂会学到错标签 |
| C8 | 交接文档、BibTeX、假设里的判定标准都在 | 03/04 拿不到东西 |

## 4. 想逐项手工复核（不跑汇总脚本）

```bash
cd topic2-vlm-games/generators/maze_py

# 1) 重新生成 24 盘小样本（约 1 秒）
python gen.py --output ../../my-data/maze-sample --sample --seed 20251210 --force

# 2) 官方排重闸门
python ../state_guard.py ../../my-data/maze-train/data.json
# → {"samples": 5400, "overlap_rows": 0, "overlap_ids": []}

# 3) 用官方 504 条自证（约 3 秒）
python verify_official.py
# → 84 盘 / 504 条：确定性重算 84/84、路径自证 84/84、静态文本逐字一致 84/84

# 4) 按棋盘切分（01 的脚本，seed 42）
python ../split_by_state.py ../../my-data/maze-train/data.json --val-fraction 0.1
# → train 4860 题/810 盘，val 540 题/90 盘，train_val_overlap_boards: 0
```

复现性也能手验：把第 1 步跑两次到不同目录，`Get-FileHash`（或 `sha256sum`）比 `data.json`，
本机结果为 `1d2138273ac4…`；再逐张比 `images/*.png`，24 张全同。

## 5. 常见 FAIL 与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| `PermissionError: [WinError 5]` / `拒绝访问` | 脚本把临时目录建在系统 temp，被沙箱拦 | 已改为建在 `my-data/.acceptance`；若仍报，把 `--keep-tmp` 打开看路径 |
| `ModuleNotFoundError: numpy/PIL` | Python 没装依赖 | `pip install numpy pillow` |
| C6 渲染误差 > 2/255 | 换了字体（官方 Arial、字号 20），或改了线宽/颜色 | 检查 `mazegen.py` 的 `GRID_RGB=(192,192,192)`、`CELL=30`、`LABEL_SIZE=20`、`WALL_RGB=(173,216,230)` |
| C3/C4 失败 | `data.json` 被手工改过，或切分脚本换了 seed 规则 | 重新 `gen.py` + `split_by_state.py`，别手改 |
| C7 失败 | 文本网格是用旧版图像数据生成的 | `gen.py --text-grid` 重跑 |

## 6. 数据在哪、怎么交给 03

| 内容 | 路径 | 大小 |
|---|---|---|
| 图像版训练集（900 盘 / 5400 题）→ 已切分 | `my-data/maze-train/`：`data.json`、`train.json`（810 盘/4860 题）、`val.json`（90 盘/540 题）、`split-report.json` | 整个目录 46.6 MB |
| 文本网格版（H2） | `my-data/maze-train/data_textgrid.json` | 13.9 MB |
| 小样本（24 盘 / 144 题） | `my-data/maze-sample/` | 1.2 MB |
| 官方自证报告 | `topic2-vlm-games/docs/verify-report.json` | 6 KB |

`data.json` 在 git 里只是**标记文件**，真实内容需要 `git lfs pull`；验收脚本读的是本地实际文件。
03 只要把"数据集根目录 + train.json/val.json"接进训练配置即可，图片路径相对根目录。

## 7. 已知偏差（必须写进报告，别当没看见）

1. **渲染不是逐像素相同**：84 张里 0 张完全一致，平均差 0.952/255，明显不同像素 1.12%。
   差异来源经逐像素定位只有三处：坐标标签的字形抗锯齿（左/上两条标签带）、玩家红圆盘边缘的 1 px
   抗锯齿、以及极少数网格线像素。棋盘内部（墙体/空地/网格线）与官方**逐像素完全一致**。
2. **选项顺序不同**：官方用 `HashSet` 顺序（随 JVM 而变），我做了确定性排序，答案标签按排序后重算，
   所以"选项文字集合相同、标签可能不同"。这不影响正确性，但报告里别声称"选项顺序一致"。
3. **qa4 的回合数依赖生成时那条 DFS 路径**，不是最少回合数。数据自洽（qa3 路径与 qa4 回合数一致），
   但同一棋盘换一次随机种子会得到不同目标值——这是官方生成器本来的性质，我保留未改。

# Maze 数据生成（Python 复刻版）

参考生成器是 Java（`generators/maze/`）。本目录是它的 Python 复刻，用来**产出自用的 Maze 训练/验证数据**。
课程允许改写生成器，但要求"须确保正确实现完整游戏状态的测试集排除逻辑"——这一条是下面第 3 节的硬约束，
本实现与官方 `generators/state_guard.py` 双向对齐并通过校验。

## 1. 为什么不用原版 Java

| 原因 | 说明 |
|---|---|
| 可复现 | 原版 `MazeGen` 用无种子的 `new Random()`，同一台机器两次生成都不一样，无法复现实验。复刻版所有随机源都由 `--seed` 决定，逐字节可复现。 |
| 可审计 | 题目模板、选项顺序、`analysis` 文本必须在训练侧和评测侧一致；Python 版本可以直接和官方 504 条测试样本逐条比对（见第 4 节）。 |
| 无 JDK 依赖 | 本机没有 JDK，服务器上装 JDK 又要额外时间；Python 版本在任意环境 `python gen.py` 即可。 |

## 2. 与原生成器的差异（全部为有意为之）

1. **随机源可播种**：迷宫 DFS、玩家/终点落点、qa6 方向、干扰项路径都由 `random.Random(seed)` 驱动；原版无种子。
2. **选项顺序确定化**：原版把选项放进 `HashSet` 再输出，顺序依赖 JVM 的 hash 迭代，跨语言不可复现。复刻版对选项文本做稳定排序（`AvailableDirections` 先按长度再按字典序），**答案字母按排序后的位置重新计算**，因此标签与文本的对应关系始终正确。
3. **排除逻辑保持原意并加强**：每生成一个棋盘就把完整状态（`{maze, size, playerPosition, endPosition}`）序列化后查表；官方测试集的 504 个状态在生成前一次性载入内存，命中即丢弃重画。同时维护本次生成内部已用状态的集合，避免同一批数据里出现重复棋盘。
4. **图像渲染**：几何完全一致（格子 30px、四周留白 50px、标签 Arial 20、蓝墙 `(173,216,230)`、红玩家/绿终点圆点直径 15、网格线 `(192,192,192)`）。栅格化方式略有不同（PIL 硬边界 vs Java2D 抗锯齿），见第 4 节的逐像素验证结果。

## 3. 用法

```bash
# 依赖：python3 + Pillow + numpy（服务器 conda 环境自带）
python gen.py --output ../../my-data/maze-train --small 300 --medium 300 --large 300 --seed 20251210
python gen.py --output ../../my-data/maze-sample --sample --seed 20251210   # 每尺寸 8 个棋盘，联调用

# 按棋盘切分训练/验证：用跨游戏统一脚本（01 提供，同一棋盘的 6 道题只会落在同一侧）
python ../split_by_state.py ../../my-data/maze-train/data.json --val-fraction 0.1

# 校验：与官方 504 条测试样本逐条比对（答案、路径合法性、文本、渲染）
python verify_official.py
```

产出目录结构（与官方测试集同约定，`image` / `state` 字段**相对数据集根目录**）：

```
maze-train/
  data.json          # 5400 条问答的 JSON 列表
  images/            # image_00000.png ...
  states/            # state_00000.json ...
  train.json         # 切分后：4860 条（训练侧，权威文件）
  val.json           # 切分后：540 条（验证侧）
  split-report.json  # 切分统计：棋盘数/题数/重叠数（seed 固定 42）
```

切分用 `generators/split_by_state.py`（跨游戏统一，Sokoban 同款）。它按完整状态去重切分，
报告里的 `train_val_overlap_boards` 必须为 0。

## 4. 数据契约（与官方 `test_data/games_data_test.json` 完全一致）

每条记录 13 个字段，顺序固定为：

`game_name, data_id, qa_type, question_id, question_description, image, state, plot_level, qa_level, question, answer, options, analysis`

- `data_id` 形如 `maze_00037_02`（棋盘序号 + 题号），`image` = `images/image_00037.png`，`state` = `states/state_00037.json`。
- 每个棋盘 **6 道题**，顺序固定：qa1/qa2 是 Target Perception（易），qa5 也是 Target Perception（易），qa3/qa6 是 State Prediction（中），qa4 是 State Prediction（难，`TurnCount`）。
- **qa4 没有 `options` 字段**（原版 Gson 序列化时丢弃 null 字段），答案是一个数字字符串。下游解析必须容忍缺字段。
- `plot_level`：9×9=Easy、11×11=Medium、13×13=Hard；`qa_level`：qa1/2/5=Easy、qa3/6=Medium、qa4=Hard。
- `answer` 是**选项字母**（qa4 是数字），与 `options` 同序对应；选项文本形如 `"A. up, left"`。

## 5. 校验结果（`verify_official.py`，2026-12-10，84 棋盘 / 504 题）

| 检查 | 覆盖 | 结果 |
|---|---|---|
| 确定性答案重算（qa1/qa2 坐标、qa5 可行方向、qa6 移动后位置） | 336 题 | 336/336 与官方答案一致 |
| qa3 路径自证：官方答案的每步移动合法、起点为玩家、终点为终点 | 84 题 | 84/84 |
| qa4 圈数自证：官方答案圈数 == 官方 qa3 路径的圈数 | 84 题 | 84/84 |
| 静态文本逐字一致（题干、规则、选项集合；qa1/2/5/6 的 analysis 也含在内） | 504 题 | 六类各 84/84 |
| 渲染：用官方 state 重绘，与原图逐像素比较 | 84 张 | 迷宫网格与墙/空地**逐像素相同**；差异只在字体抗锯齿（平均 L1 0.95/255，占 1.1% 像素） |

> 结论：复刻版产出的数据与官方测试样本**格式一致、答案一致、视觉观感一致**。qa3 的路径因 DFS 随机性不同不追求与官方相同，只要求"路径合法且圈数与答案匹配"。

## 6. 规模与成本

- 900 个棋盘（每尺寸 300）= 5400 条问答，图片约 33 MB，纯 CPU 生成约 2 分钟。
- 官方测试集是 84 棋盘 / 504 题；自用训练集比测试集大约 10 倍，足够做 SFT，又不会把 4090 的预算耗在数据上。
- 若要扩量，改 `--small/--medium/--large` 即可；数据量翻倍对生成时间近似线性。

## 7. 文本网格版（给 03 的 H2 配对实验用）

加 `--text-grid` 会额外写一份 `data_textgrid.json`：**同一批棋盘、同一批题目、同一批答案**，
只把"看图片"换成"读字符网格"，用于训练"看图 → 符号化"这一层（见 `docs/hypothesis_03.md` 的 H2）。

```
**Rules:**
1. ... The maze is given below as a text grid, one character per cell.
3. '#' is a wall (obstacle), '.' is an empty cell, 'P' is the player, 'G' is the goal.
**Grid:**
```
     col: 0 1 2 3 4 5 6 7 8
row  0: # # # # # # # # #
row  1: # . . . . . . . #
row  3: # . . . # P . . #
row  7: # . # G . . . . #
```
**Question:** Which of the following are the coordinates of the player?
```

- 每条记录多一个 `input_modality: "text_grid"` 字段；`image` 字段仍指向原图（保持 schema 兼容），
  训练时若要做**纯文本配对**就忽略 image，若要做**图文配对**就照常喂图。
- 已核对：`data_textgrid.json` 与 `data.json` 逐条同序，`answer` 与 `options` 完全一致。

## 8. 已知限制 / 交给 03 的注意事项

- `TurnCount`（qa4）的正确答案依赖生成时 DFS 走的路径，**不是最短路径**。我们自己生成的数据与官方同源同规则，所以训练目标一致；但不要用"最少步数"重新标注，否则会和官方的答案分布冲突。
- 验证集（`val.json`）只是**域内**验证，不能当泛化证据。真正的泛化要看官方测试集里的 Snake。
- 本目录只负责 Maze。Sokoban 由 01 负责；Snake 的生成必须在服务器上用 Java 生成器（见 `generators/README.md`）。
- 所有产出都应由 seed + 命令复现，`my-data/` 不入库（见仓库根 `.gitignore`）。

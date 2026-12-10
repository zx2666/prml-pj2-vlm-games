# 02 → 01 / 03 交接（一页版）

**一句话：不用等他们交付再开工。** 02 的数据已按"默认约定"落盘，01/03 只需要回答"改/不改"，不回答就照现在的跑。

## 我交付的目录 `my-data/maze-train/`

| 文件 | 内容 |
|---|---|
| `data.json` | 5400 条训练/验证题（900 棋盘 × 6 题） |
| `data_textgrid.json` | 同 5400 条，答案/选项逐条一致，输入换成文本网格（H2 用） |
| `images/` `states/` | 900 张 PNG + 900 个 state JSON |
| `train.json` / `val.json` / `split.json` | 按棋盘切分：810 棋盘 4860 题 / 90 棋盘 540 题 |
| `meta.json` | seed、计数、排重命中、`data.json` 的 sha256 |
| `guard.json` | 官方 `state_guard.py` 审计输出（overlap_rows = 0） |

联调用 `my-data/maze-sample/`（24 棋盘 144 题），30 秒能过完格式。

## 字段契约（与官方测试集逐字段一致）

`game_name, data_id, qa_type, question_id, question_description, image, state, plot_level, qa_level, question, answer, options, analysis`

三条硬约束：

1. `image` / `state` 是**相对数据集根目录**的路径（`images/image_00000.png`），与 `evaluation/infer.py` 的 `data_dir / sample["image"]` 对齐。
2. **qa4（TurnCount）没有 `options` 键**，不是 `null`、不是空列表 —— 官方就是这么写的，加载器必须容忍缺键。
3. `answer` 是选项字母（无选项题为数字串）；`question_id` 1–6 固定对应 6 种题。

## 需要 01 回答的 3 件事（不答 = 按右列默认）

| # | 问题 | 默认 |
|---|---|---|
| 1 | 图像路径用相对数据集根还是绝对路径？ | 相对（与我一致，训练脚本自己拼根目录） |
| 2 | 共享切分脚本输出是每游戏一份 train/val，还是全局 manifest？ | 每游戏一份，`data.json` 字段不变，另存 `split.json` 记录哪些 state 在哪侧 |
| 3 | Sokoban 的无 `options` 题也写成"缺键"吗？ | 是，同样缺键 |

## 需要 03 回答的 3 件事（不答 = 按右列默认）

| # | 问题 | 默认 |
|---|---|---|
| 1 | 主假设用 H1（感知/状态监督）还是 H2（图文配对）？ | H1 —— 数据已经现成，可以直接开跑 |
| 2 | 喂哪份数据？ | H1 用 `data.json`；H2 用 `data.json` + `data_textgrid.json` 按 `data_id` 对齐配对 |
| 3 | 一图 6 题算 6 个样本，还是 group 成 1 条？ | 算 6 个样本（与官方测试集一致），共 5400 条 |

## 谁也不许动

1. `test_data/` 下任何文件 —— 官方按 sha256 校验，改了评测直接红。
2. 已生成数据里"qa4 缺 `options` 键"的写法。

## 复制给 01 的话

> 02 的 Maze 数据好了：`my-data/maze-train/data.json`（5400 条，13 字段，与官方测试集同构），切分在 `split.json`（按棋盘 810/90，不会同图泄题）。只问三件事，不回我就按默认走：
> 1）图像/状态路径我用的相对数据集根（`images/image_00000.png`），你那边也这样拼吗？
> 2）共享切分脚本你打算输出每游戏一份 train/val，还是全局 manifest？
> 3）Sokoban 的无选项题也照官方写成"缺 options 键"吗？

## 复制给 03 的话

> 02 的 Maze 数据可以开训了，不用等：`my-data/maze-train/data.json`（5400 条）+ `split.json`（810 棋盘训练 / 90 验证）。另外给了同批文本网格版 `data_textgrid.json`，两版答案逐条一致。
> 1）主假设定 H1 还是 H2？不定我按 H1 准备。
> 2）喂数据：H1 用 data.json；H2 用两份按 data_id 配对。
> 3）一图 6 题我按 6 个独立样本给的，你那边 collator 也这样算吗？
> 想先跑通格式就用 `my-data/maze-sample/`（144 条）。

# 02 → 01 / 03 交接（一页版）

**一句话：不用等他们交付再开工。** 02 的数据已按"默认约定"落盘，01/03 只需要回答"改/不改"，不回答就照现在的跑。

## 我交付的目录 `my-data/maze-train/`

| 文件 | 内容 |
|---|---|
| `data.json` | 5400 条训练/验证题（900 棋盘 × 6 题） |
| `data_textgrid.json` | 同 5400 条，答案/选项逐条一致，输入换成文本网格（H2 用） |
| `images/` `states/` | 900 张 PNG + 900 个 state JSON |
| `train.json` / `val.json` / `split-report.json` | 按棋盘切分：810 棋盘 4860 题 / 90 棋盘 540 题（用 01 的统一脚本 `generators/split_by_state.py`） |
| `meta.json` | seed、计数、排重命中、`data.json` 的 sha256 |
| `guard.json` | 官方 `state_guard.py` 审计输出（overlap_rows = 0） |

联调用 `my-data/maze-sample/`（24 棋盘 144 题），30 秒能过完格式。

**本地验收（一条命令，8 项全过，5.7 秒）：** `cd topic2-vlm-games && python generators/maze_py/acceptance.py`
明细见 `docs/acceptance-02.md`（含每项证明什么、失败怎么查、三条已知偏差）。

**数据在服务器上的固定路径：** `~/prml-pj/my-data/maze-train/`。**必须在服务器上用 `--seed 20251210`
自己跑一遍生成**（仓库里只有生成器、没有图，别手工拷别人的），三条命令 + 四个 sha256 校验值见
`docs/server-data-layout.md`。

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
| 2 | 共享切分脚本输出是每游戏一份 train/val，还是全局 manifest？ | 已定：每游戏一份 `train.json` / `val.json` / `split-report.json`，`data.json` 字段不变（用 01 的 `generators/split_by_state.py`） |
| 3 | Sokoban 的无 `options` 题也写成"缺键"吗？ | 无需回答：官方 Sokoban 503 条**全部有 options**，缺键只发生在 Maze 的 qa4 |

## 需要 03 回答的 3 件事（不答 = 按右列默认）

| # | 问题 | 默认 |
|---|---|---|
| 1 | 主假设用 H1（感知/状态监督）还是 H2（图文配对）？ | H1 —— 数据已经现成，可以直接开跑 |
| 2 | 喂哪份数据？ | H1 用 `data.json`；H2 用 `data.json` + `data_textgrid.json` 按 `data_id` 对齐配对 |
| 3 | 一图 6 题算 6 个样本，还是 group 成 1 条？ | 算 6 个样本（与官方测试集一致），共 5400 条 |

## 谁也不许动

1. `test_data/` 下任何文件 —— 官方按 sha256 校验，改了评测直接红。
2. 已生成数据里"qa4 缺 `options` 键"的写法。

## 01 的 Sokoban v1 审阅（2026-12-13）

git 上只多了一个 `generators/split_by_state.py`（PR #1），**396 条数据本身没进仓库** —— `topic2-vlm-games/.gitignore` 里有 `/my-data/`，我的 Maze 数据同理也只在本地。所以 03 现在拿不到 Sokoban 数据。

| 项 | 01 的报告 | 基线（我按官方测试集实测） |
|---|---|---|
| 规模 | 99 棋盘 / 396 题 | 官方 126 棋盘 / 503 题 |
| 每盘题数 | 357 / 89 ≈ 4.01 | 6 题 × 63 盘 + 2 题 × 62 盘 + 1 题 × 1 盘 |
| 图像体积 | — | 官方 Sokoban 图约 77 KB/张 → 99 张约 7.6 MB，进 git 放得下 |
| 切分 | 无重叠、过官方查重 | 我在 Maze 上复跑他的脚本：810/90、重叠 0，脚本确实通用，已采用 |

## 复制给 01 的话（Sokoban v1 三个问题）

> Sokoban 那 396 条我这边看不到：git 上只有 `split_by_state.py`，数据被 `.gitignore` 的 `/my-data/` 挡住了（我的 Maze 也一样）。三件事：
> 1）数据怎么给 03？Sokoban 图 77 KB/张、99 张约 7.6 MB，直接提交 `data.json` + `states/` + `images/` 放得下；不想进 git 就打 zip 传共享盘。
> 2）每盘题数分布是什么？官方 Sokoban 是 63 盘 6 题 + 62 盘 2 题 + 1 盘 1 题，你这边 357/89 ≈ 4.01，怕是固定 4 题一档，跟测试分布对不上。
> 3）要不要扩到 1500+ 棋盘？现在 Maze 5400 条、Sokoban 396 条，混合训练里 Sokoban 只占 6.8%，3B 模型容易被 Maze 淹没。

## 复制给 03 的话

> 02 的 Maze 数据可以开训了，不用等：`my-data/maze-train/data.json`（5400 条）+ `train.json` / `val.json`（810 棋盘训练 / 90 验证，用 01 的统一切分脚本）。另外给了同批文本网格版 `data_textgrid.json`，两版答案逐条一致。
> 1）主假设定 H1 还是 H2？不定我按 H1 准备。
> 2）喂数据：H1 用 data.json；H2 用两份按 data_id 配对。
> 3）一图 6 题我按 6 个独立样本给的，你那边 collator 也这样算吗？
> 想先跑通格式就用 `my-data/maze-sample/`（144 条）。

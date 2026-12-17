# 历史版本 · 任务 03 → 04 平衡续训版交接说明

> 2026 年 12 月 17 日已更新主版本。04 请使用 [compact-400 交接说明](../training/main_sft/README.md)。下文保留 12 月 15 日的记录，供复现和对照。

2026 年 12 月 15 日｜**定版模型：静态网格定位与密集计数平衡续训版**

## 04 直接使用的模型

```text
/home/g36/prml-pj/balanced-readout-v1/balanced/model
```

目录里是已合并 LoRA 的完整 Hugging Face 模型，含两个权重分片、分片索引、分词器、视觉处理器和聊天模板，合计约 7.1 GiB。模型对应续训检查点 `checkpoint-1449`，合并及权重更新检查已通过。正式训练、域内评测和官方评测的 Slurm 作业分别为 `14278`、`14280`、`14283`。

## 训练配置

| 项目 | 实际设置 |
|---|---|
| 模型与初始化 | 课程 Qwen2.5-VL-3B-Instruct 系列；从 V1 已合并权重 `/home/g36/prml-pj/gridreadout-v1/full/model` 开始 |
| 数据 | 共 11,585 道训练题，包括 Sokoban 5,933 道、Maze 4,860 道、V1 静态定位题 528 道、V2 静态密集计数题 264 道。图表题按题数 2:1 配比 |
| 监督与数据检查 | 仅答案 JSON 监督。训练与域内验证按完整棋盘状态排重，并检查官方状态排除清单。图表为静态非游戏图 |
| LoRA | `all-linear`，rank 16、alpha 32、dropout 0.05；语言、视觉和视觉投影模块参与 LoRA 更新 |
| 优化 | BF16、SDPA、梯度检查点；学习率 `2e-5`，cosine，warmup 3%；单卡 batch 1，梯度累积 8，有效 batch 8 |
| 训练规模 | 单张课程 RTX 4090 D，一轮、1,449 步；最大序列长度 4,096，图像像素上限 401,408；训练和数据加载种子 42，配比脚本种子 63907 |
| 检查点 | 每 250 步验证并保存，按域内验证损失选检查点。本次选中第 1,449 步，验证损失 0.07817996 |
| 代码与环境 | 课程代码检出提交 `4845b1dd3025cdc27c2c51b0ad7615edd47fa0c4`；训练环境 `/home/g36/prml-pj/.venv`，评测环境 `/home/g36/prml-pj/.eval-venv` |

## 选模与官方成绩

同一份自划域内验证集包含 Sokoban 653 题、Maze 540 题。按两游戏准确率的算术平均选模，结果先写入 `frozen.json`，随后完成官方评测。

| 域内验证 | V1 | 平衡续训版 |
|---|---:|---:|
| Sokoban | 467/653 | **484/653** |
| Maze | **431/540** | 427/540 |
| 两游戏平均 | 75.67% | **76.60%** |

| 官方测试 | V1 | 定版模型 |
|---|---:|---:|
| Sokoban | 366/503（72.76%） | **380/503（75.55%）** |
| Maze | 401/504（79.56%） | **402/504（79.76%）** |
| Snake | 155/500（31.00%） | **159/500（31.80%）** |

定版模型的 Snake 分项各 100 题。蛇头定位 **48**、食物定位 **50**、长度计数 **5**、动作结果预测 **43**、最短路径 **13**。与 V1 相比净增 4 题。配比设计参考了此前的错误分析，这轮结果应标为探索性后续实验。未运行等量回放对照，现有结果无法分离配比和继续训练的贡献。

## 复现步骤

### 04 重跑官方评测

在课程服务器的 Slurm GPU 作业内运行以下命令。沿用官方入口、提示词、温度 0 和最大生成长度 4,096。使用新的输出目录和运行名保存本次复测。

```bash
p=/home/g36/prml-pj
cd "$p/gridreadout-v2-repo/topic2-vlm-games"
export HF_HUB_OFFLINE=1
"$p/.eval-venv/bin/python" evaluate.py   --model "$p/balanced-readout-v1/balanced/model"   --output-dir "$p/balanced-readout-v1/role04-recheck"   --run-name balanced-official
```

### 重建训练数据并复跑训练

在课程服务器上使用新目录。第一个命令用已有 V1、V2 数据目录重建配比；正式训练读取生成目录下的 `balanced/`。训练命令在单卡 Slurm GPU 作业内运行，脚本会训练、选检查点、合并和校验权重。

```bash
p=/home/g36/prml-pj
e="$p/balanced-readout-v1"
r=$(mktemp -d "$p/balanced-repro.XXXXXX")
python3 "$e/prepare_balanced.py"   "$p/gridreadout-v1/data" "$p/gridreadout-v2/data" "$r/data"

cd "$p/gridreadout-v2-repo/topic2-vlm-games"
source "$p/.venv/bin/activate"
export HF_HUB_OFFLINE=1 ROLE03_INITIAL_MODEL="$p/gridreadout-v1/full/model"
export ROLE03_FREEZE_VIT=false ROLE03_FREEZE_ALIGNER=false
export ROLE03_LEARNING_RATE=0.00002 ROLE03_EVAL_STEPS=250 MAX_PIXELS=401408
bash training/role03.sbatch "$r/data/balanced" full "$r/trained"
```

训练结束后，用上面的 `evaluate.py` 对新模型运行域内验证。把模型路径换成 `$r/trained/model`，加上 `--games sokoban maze --data-dir "$p/refinement-v1/dev"`，再和 V1 的域内结果比较。若复跑官方测试，使用不带这两个参数的官方命令。

## 服务器原始记录

以下路径均相对于 `/home/g36/prml-pj/balanced-readout-v1/`。

| 文件或目录 | 用途 |
|---|---|
| `prepare_balanced.py`、`select-two.sbatch` | 配比脚本和实际选模／官方评测入口 |
| `data/balanced/data-audit.json` | 数据量、配比、种子、排重记录和验证集摘要 |
| `balanced/environment.txt`、`balanced/checkpoints/args.json`、`balanced/train.log` | 训练依赖、参数和日志 |
| `balanced/selection.json`、`frozen.json` | 检查点与模型定版记录 |
| `official-selected/evaluation/by_game.csv` | 三个游戏的官方总成绩 |
| `official-selected/evaluation/snake/samples.jsonl` | Snake 逐题评分 |
| `official-selected/games/`、`official-selected/protocol.json`、`official-selected/completion.json` | 原始回答、评测协议和完成校验 |

V1 的域内对照为 `/home/g36/prml-pj/gridreadout-v2/dev-v1`，V1 的官方评测为 `/home/g36/prml-pj/gridreadout-v1/official-readout`。

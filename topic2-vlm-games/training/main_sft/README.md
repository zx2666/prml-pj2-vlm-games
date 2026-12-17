# 03 → 04 主版本交接 · compact-400

2026-12-17。当前主版本是短算式续训第 400 步的合并模型。域内验证均分 **76.6163%**，官方 Snake **33.60%**，三游戏官方等权均分 **62.64%**。官方 1,507 题均提取到答案，无截断或推理错误。

## 04 使用的文件

以下路径相对组内课程服务器的 `$HOME/prml-pj/`。使用完整的 Hugging Face 模型目录，包含两个权重分片、索引、配置、处理器和分词器。

| 用途 | 路径 |
|---|---|
| 主模型 | `maze-main-sft-01/compact/model-400/` |
| 指向主模型的链接 | `maze-main-sft-01/main-model` |
| 域内选模记录 | `maze-main-sft-01/frozen.json` |
| 官方评测原始输出和计分 | `maze-main-sft-01/official-main/` |
| 逐题分析 | `maze-main-sft-01/official-main/evaluation/<game>/samples.jsonl` |

公开仓库提供[汇总表](results/summary.csv)、[官方分游戏计分表](results/by_game.csv)和[选模及成绩明细](results/results.json)。明细里的模型路径已改为相对路径。模型权重、训练数据和逐题输出保留在组目录。

## 评测结果

| 官方测试 | 12 月 15 日平衡版 | 本轮续训前 | 主版本 |
|---|---:|---:|---:|
| Sokoban | 380/503 | 375/503 | 375/503 · 74.55% |
| Maze | 402/504 | 397/504 | 402/504 · 79.76% |
| Snake | 159/500 | 168/500 | 168/500 · 33.60% |
| 三游戏等权均分 | 62.37% | 62.31% | **62.64%** |

主版本与续训前相比，Maze 多答对 5 题，Sokoban 和 Snake 总答对数持平。Maze 截断从 6 题降至 0 题。分项变化无法单独归因于截断修复。官方域内均分为 77.1573%，只用于结果分析。

## 域内选模

| 方案 | Sokoban 验证 | Maze 验证 | 等权均分 | 截断 |
|---|---:|---:|---:|---:|
| 续训前 | 469/653 | 435/540 | 76.1890% | 5 |
| 纯答案 200 步 | 481/653 | 429/540 | 76.5522% | 0 |
| 纯答案 400 步 | 478/653 | 431/540 | 76.5077% | 0 |
| 短算式 200 步 | 469/653 | 431/540 | 75.8186% | 0 |
| **短算式 400 步** | **477/653** | **433/540** | **76.6163%** | **0** |

[事先固定的规则](source/rule.json)要求原始域内验证集上无推理错误、无截断、无缺失答案，且两游戏准确率的算术平均值严格高于 76.60%。在合格检查点中取均分最高者。主版本仅高出门槛 0.0163 个百分点。将两游戏题目直接合并得到的 910/1193 是另一种统计口径。

本轮属于看过先前测试表现后的探索性续训。四个检查点之间的选择只依据域内验证，确定权重后才运行官方测试。Snake 仅用于泛化分析。

## 训练方法

基座为 Qwen2.5-VL-3B-Instruct。本轮从组内已有的 `maze-path-count-01/candidate/model` 继续训练。该模型在[平衡版](../../docs/role04-balanced-handoff.md)基础上增加了 Maze 方向题换序、等长路径干扰项与计数监督。本轮保留其视觉编码器与投影层，只更新语言侧 LoRA。

两组使用相同的 3,200 道训练题、图像顺序和随机种子。包括 1,600 道 Sokoban、1,280 道 Maze 及 320 道已有静态网格问答。沿用原始域内划分并按完整状态排重。纯答案组输出 JSON。短算式组给 600 道转弯计数题和 520 道曼哈顿距离题增加一行计算，末行仍为 JSON。转弯数按连续方向段数减一计算，不要求模型列举整段移动序列。详见[样本构建](source/prepare_main.py)、[纯答案数据检查](results/answer-audit.json)与[短算式数据检查](results/compact-audit.json)。

两组各用一张 GPU 训练一轮。LoRA rank 16、alpha 32、dropout 0.05，学习率 1e-5，cosine，warmup 3%，BF16、SDPA，单卡 batch 1，梯度累积 8，最大序列长度 4096，训练像素上限 401408，抽样种子 120178，训练种子 42。作业 16903 准备数据，16904 和 16905 分别训练两组，16906 选模并评测。

## 复现与核验

从仓库根目录进入本目录。仅核验脚本哈希、选模计算和官方计数时，无需 GPU。

```bash
cd topic2-vlm-games/training/main_sft
bash reproduce.sh --check
```

已有主模型时，在课程服务器的 Slurm 节点按下面的方式重新评测。原评测输出保持不变。官方提示词和计分逻辑沿用课程代码，温度 0，最大生成长度 4096。

```bash
p="$HOME/prml-pj"
cd "$p/skills-repo/topic2-vlm-games"
source "$p/.eval-venv/bin/activate"
srun -p debug --gres=gpu:1 -t 00:25:00 python evaluate.py \
  --model "$p/maze-main-sft-01/compact/model-400" \
  --output-dir "$p/maze-main-sft-01" --run-name "review-$(date +%Y%m%d-%H%M%S)"
```

完整重跑本轮续训需要课程服务器的现有前置模型、数据与环境。保留 `$HOME/prml-pj` 下的 `maze-path-count-01`、`balanced-readout-v1/data/balanced`、`refinement-v1/dev`、`my-data` 及其引用的静态图像、`.venv`、`.eval-venv` 和 [skills-repo 对应版本](results/engine-commit.txt)。公开仓库单独下载后无法从零重建这些前置产物。

在本目录执行 `bash reproduce.sh --submit` 会新建实验目录并提交数据准备、两组训练和选模评测作业，消耗课程算力。请使用这个入口，避免直接运行 `source/` 下引用历史输出路径的原始脚本。新作业只会对达标模型运行官方评测。

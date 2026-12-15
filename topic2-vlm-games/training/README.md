# 03 微调、选模与导出

以课程提供的 Qwen2.5-VL-3B-Instruct 为基座，使用 Sokoban 和 Maze 的图像问答做 LoRA SFT。主实验使用生成器给出的分析过程，最后一行是官方评测可读的 JSON 答案。首轮使用现有全部合规题型。02 提出的按监督类型分组对照须另行固定数据、步数和比较方案，在本次训练里不作 H1 或 H2 的结论。

## 数据版本和入口

| 游戏 | 训练问答 | 验证问答 | 来源 |
|---|---:|---:|---|
| Sokoban | 5,933 | 653 | 01 的 Sokoban v1，Git 提交 `406df5d82e1ad6734653bbe3bff46a01c98fa79a` |
| Maze | 4,860 | 540 | 02 的 Python 生成器，9×9、11×11、13×13 各 300 个棋盘，种子 `20251210` |

在仓库的 `topic2-vlm-games` 目录执行。已有课程虚拟环境时，先激活环境，检查 `swift --version`。本配置使用 ms-swift 4.5.3。自建训练环境可在课程支持的 PyTorch CUDA 环境上安装 `ms-swift==4.5.3`、`transformers==5.16.1`、`qwen-vl-utils==0.0.14`、`peft==0.20.0` 和 `requirements-generation.txt` 的生成依赖。评测所用的 vLLM 不参与 03 的训练。

```bash
set -o pipefail
git fetch --depth=1 origin 406df5d82e1ad6734653bbe3bff46a01c98fa79a
data="$HOME/prml-pj/my-data"
mkdir -p "$data/sokoban-v1"
git -C .. archive '406df5d:topic2-vlm-games/my-data/sokoban-v1' | tar -x -C "$data/sokoban-v1"

python generators/maze_py/gen.py --output "$data/maze-train" \
  --small 300 --medium 300 --large 300 --seed 20251210 --text-grid
python generators/split_by_state.py "$data/maze-train/data.json" --val-fraction 0.1
sha256sum "$data/maze-train"/{data.json,data_textgrid.json,train.json,val.json}

python training/prepare.py --sokoban "$data/sokoban-v1" --maze "$data/maze-train" \
  --output "$data/role03-smoke" --limit-per-game 8
python training/prepare.py --sokoban "$data/sokoban-v1" --maze "$data/maze-train" \
  --output "$data/role03-full"
```

Maze 的四个 SHA-256 应与 [02 的交接约定](../docs/server-data-layout.md)一致。转换时检查图片、题型和答案格式，分别核对两种游戏的训练和验证状态以及官方排除名单。验证通过时输出 `data-audit.json` 和两个 JSONL。发生失败时保留原始输入并使用新的输出目录重新转换。已经存在的正式数据目录可以复用。

## Slurm 试跑和正式运行

```bash
runs="$HOME/prml-pj/role03-runs"
mkdir -p "$runs"
smoke=$(sbatch --parsable -p debug -t 00:45:00 \
  -o "$runs/smoke-%j.log" training/role03.sbatch "$data/role03-smoke" smoke "$runs/smoke")
squeue -j "$smoke"
```

试跑完成后查阅 `$runs/smoke/selection.json`。该 JSON 记录两步试跑选出的 checkpoint、独立域内验证损失和权重验证。通过后提交正式任务。

```bash
job=$(sbatch --parsable -p train -t 08:00:00 \
  -o "$runs/full-%j.log" training/role03.sbatch "$data/role03-full" full "$runs/full")
squeue -j "$job"
```

正式训练一轮，LoRA rank 16，学习率 `1e-4`，单卡梯度累加 8 次，按综合域内验证损失选模型。每 250 步保存并验证，保留最佳和最后的 checkpoint。中断续跑时，传入新的 run 目录及原 checkpoint 路径作为第 4 个参数，保留原训练目录和输入数据。

## 交给 04 的文件

- `full/model/`：合并后的完整 Hugging Face 模型目录。
- `full/selection.json`：实际选用的 checkpoint、验证损失、更新确认与权重分片清单。
- `full/data-audit.json`、`full/environment.txt`、`full/train.log` 和 `full/export.log`：数据版本、环境、训练及导出记录。

04 用定版的 `full/model/` 和课程 `evaluate.py` 进行正式测试。03 的训练和选模只依赖自行划出的域内训练与验证数据。

## 04 可直接使用的定版模型（2026-12-14）

在课程账号 g36 中，将评测程序的模型路径设为：

```text
/home/g36/prml-pj/role03-runs/full/model
```

试跑 12547 每种游戏各取 8 条训练和 8 条验证问答，完成 2 次更新和合并导出检查。全量数据预先转换，正式训练在试跑成功后启动。正式作业 12548 使用上述合并数据，运行 1 小时 44 分 31 秒，成功完成一轮。域内验证选中第 1350 步，验证损失为 0.00765351。两份合并权重均通过检查。

服务器的 `/home/g36/prml-pj/role03-runs/full/` 保存了 `selection.json`、`data-audit.json`、`environment.txt`、`train.log` 和 `export.log`。训练代码版本为 `e07df6b`，训练参数见同目录的 `role03.sbatch`，复现步骤见上文，报告方法小节见 `method.tex`。本轮使用生成器分析（如有）加答案的监督方式。答案单独监督的对照与三组官方测试结果见 `role03/sft-lora` 分支的 README。02 的题型与模态假设 H1/H2 仍未单独检验。

## 静态网格读出实验（分支 `role03/grid-readout`）

在仅答案监督之上加入静态彩色网格读出问答，检验感知类监督对未见游戏的零样本迁移，设计、数据构成、预注册选模规则与复现命令见 [readout.md](readout.md)。训练与选模只用域内验证；官方 Snake 分数仅在冻结后用于分析。

V1 官方结果（2026-12-14）：Sokoban 72.76%、Maze 79.56%、**Snake 31.00%**（155/500），域内验证胜出仅答案臂。逐题型：food_pos 53%、head_pos 46%、which_happen 42%、path 13%、snake_len 1%。V2 受控对照（密集同色计数 + 画风随机化 + 留出画风，见 [readout_v2.md](readout_v2.md) 只改计数监督。

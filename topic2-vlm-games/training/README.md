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

服务器的 `/home/g36/prml-pj/role03-runs/full/` 保存了 `selection.json`、`data-audit.json`、`environment.txt`、`train.log` 和 `export.log`。训练代码版本为 `e07df6b`，训练参数见同目录的 `role03.sbatch`，复现步骤见上文，报告方法小节见 `method.tex`。本轮使用生成器分析（如有）加答案的监督方式。仅答案监督对照已完成，三组官方测试结果见下文。02 的题型与模态假设 H1/H2 仍未单独检验。

## 监督方式对照

这项对照研究同一图像和问题下，训练目标中加入程序推理过程是否改善最终答案准确率。它单独检验监督文本的作用。02 原文的 H1 涉及题型，H2 涉及图像与文本网格配对，属于另外两个实验。

固定正式训练的数据版本、划分、顺序、初始化模型、LoRA 配置、种子和更新步数。用下列命令生成只含 JSON 答案的训练目标，随后仍使用上文的单卡一轮训练脚本。两臂按各自的域内验证损失选 checkpoint。生成目标的 token 数随干预改变，两臂损失的数值不能直接说明哪个模型答题更准确。

```bash
python training/prepare.py --sokoban "$data/sokoban-v1" --maze "$data/maze-train" \
  --supervision answer --output "$data/answer-only"
sbatch -p train -t 04:00:00 -o "$runs/answer-%j.log" \
  training/role03.sbatch "$data/answer-only" full "$runs/answer-only"
```

04 已接收的主模型在比较前锁定。使用单独的评测环境及课程的 `requirements-eval.txt`，从选题目录运行以下命令。三个模型均使用课程默认的相同提示词、温度 0、生成上限 4096 和官方规则评分；Snake 分数只用于终局分析。

```bash
results="$HOME/prml-pj/supervision-study"
python evaluate.py --model /shared/models/Qwen2.5-VL-3B-Instruct --run-name baseline --output-dir "$results"
python evaluate.py --model "$runs/full/model" --run-name reasoning --output-dir "$results"
python evaluate.py --model "$runs/answer-only/model" --run-name answer-only --output-dir "$results"
python training/compare_supervision.py "$results"
```

以每个游戏的完整准确率比较训练前后变化，报告两种监督方式准确率之差（百分点）及逐题胜负数，并给出 Snake 的探索性配对精确 McNemar 检验。同一棋盘可能有多道题，题目级检验未校正棋盘聚类。本实验仅使用一个训练种子。

### 官方测试结果（2026-12-14）

| 游戏 | 基座 | 过程加答案（定版） | 仅答案 | 过程加答案减仅答案（百分点） |
|---|---:|---:|---:|---:|
| Sokoban | 99/503（19.68%） | 400/503（79.52%） | 358/503（71.17%） | +8.35 |
| Maze | 176/504（34.92%） | 386/504（76.59%） | 390/504（77.38%） | −0.79 |
| Snake | 69/500（13.80%） | 64/500（12.80%） | 91/500（18.20%） | −5.40 |

两组均训练 1,350 步，按域内验证损失分别选出第 1,350 步（过程加答案）和第 1,250 步（仅答案）。逐行检查确认图像、问题、最终答案及顺序一致。三组完整评测共 4,521 次作答，无推理报错。Snake 有 41 题仅过程组正确、68 题仅答案组正确，题目级双侧精确 McNemar 检验 p=0.0124；只跑了一个训练种子，同棋盘多题也限制了这一检验的解释。

过程监督组在 Sokoban 多答对 42 题；在 Maze 两组相差 4 题。对域外 Snake，过程组 122 次达到 4096 token 上限，133 题未提取出答案；仅答案组这两项均为 0。这说明输出格式和长度是实际失分因素，但简短作答本身不保证解题正确。例如 Snake 的 `snake-101-path` 正确答案为 −1，基座答对，过程组达到长度上限且未提取到答案，仅答案组答 1。域内的 `sokoban-data-00001-00001` 是移动后位置预测，基座给出的选项标签为 4，过程组给出正确标签 7。

主模型在测试前已定版。按课程要求，以上 Snake 结果只用于泛化分析。04 可从组目录 `~/prml-pj/supervision-study/official-supervision-results.tgz` 取得三组逐题输出、各游戏评分、协议、完成标记和配对比较表。正式作业编号：仅答案训练 12849，主模型评测 12851，基座评测 12852，仅答案评测 12853，汇总 12854。

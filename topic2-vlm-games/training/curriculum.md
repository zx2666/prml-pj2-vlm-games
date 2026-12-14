# 按模型实测难度选择训练样本

研究目标是提高未见游戏上的泛化能力。Lu 等在 CVPR 2026 研究中发现，按模型能力选择中等难度或简单与中等难度样本，可在部分视觉任务上改善监督微调的分布外表现。Chu 等在 ICML 2025 的对照实验中也展示了用可验证结果训练的迁移潜力。本实验具体检验监督微调中的选题策略，使用程序判分估计难度，训练目标来自原生成器。[Lu 等](https://openaccess.thecvf.com/content/CVPR2026/papers/Lu_Why_Does_RL_Generalize_Better_Than_SFT_A_Data-Centric_Perspective_CVPR_2026_paper.pdf) · [Chu 等](https://proceedings.mlr.press/v267/chu25c.html)

## 实验设计

从上一轮由域内验证选出的模型初始化两组。生成 300 个新迷宫，另尝试生成 650 个新推箱子棋盘，随机种子为 20261217。先按状态指纹排除官方清单、旧训练、域内验证和上一轮新增棋盘，并合并一次生成中重复的棋盘。每种游戏的六种问题各最多抽 160 题。测量模型对每题独立使用三个固定随机种子的三次采样（温度 0.8、top-p 0.95、最多 512 个生成 token），用课程答案解析和判分规则统计答对次数。采样只在训练题池进行。

- 难度组保留答对一到两次的题，每种题型再抽取五分之一三次全对的题。
- 随机对照组从完整合规题池中抽取同游戏、同题型、同数量的问题。两组可以有部分共同样本。
- 两组都采用同一生成器监督文本、一轮训练、学习率 0.000015、相同初始模型、LoRA 设置和验证集。每 25 步执行域内验证，按各自最低验证损失选 checkpoint。
- 对候选和原模型使用同一份 1193 题的域内验证清单，以两游戏准确率的算术平均择优。平局优先保留原模型。作业先写出冻结的模型路径，然后进行官方评测。另预先安排难度组的 500 题 Snake 得分，用于分析该方法本身。Snake 题目和结果都不进入采样、训练或选模。

三次采样产生的是带噪声的难度估计。不同训练组用了等量问答，监督 token 总数可能不同。单种子结果只代表此设置。

## 服务器复现

训练代码在 `~/prml-pj/curriculum-repo/topic2-vlm-games`。在 `~/prml-pj/curriculum-v1` 建立 `pool/`，将 `dev-original` 软链接到前一轮的 `../refinement-v1/dev-candidate`。按次序用 Slurm 执行本目录的 `curriculum.sbatch`。生成阶段使用 CPU，其余阶段单卡。各阶段依赖前一步成功；组内两个训练臂可以并行。

| 阶段 | 传入作业的参数 |
|---|---|
| 新棋盘 | `gen` |
| 难度测量并构建训练集 | `measure` |
| 两组监督微调及导出 | `train curated`、`train random` |
| 域内比较 | `dev curated dev-candidate`、`dev random dev-random` |
| 写出选模决定、官方评测 | `final` |

课程的正式推理保留温度 0 和最大生成长度 4096。服务器的 `pool/difficulty.jsonl` 记录每个训练问题的答对次数，`datasets/*/data-audit.json` 记录各题型的难度分布，`selection.json` 保存域内选模结果。

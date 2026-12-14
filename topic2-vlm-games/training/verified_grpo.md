# 从课程基座开始的可验证奖励训练

实验从课程提供的 Qwen2.5-VL-3B-Instruct 初始化，不继承之前的监督微调权重。目标是检验只对答对题目给奖励的训练能否改善跨游戏泛化。课程提供的初步方案参考为 Snake 超过 20%；本实验在完整 500 题上的过线标准为至少 101 题。

训练池为 1920 道自行生成的 Sokoban 和 Maze 题。构建程序调用 difficulty 分支的状态审计和分层采样入口；不读取以往模型的难度分数。每条模型输入仅含官方风格问题和图片。训练框架单独将程序参考答案与答案格式元数据传给奖励函数。生成答案由同一份课程解析和匹配函数判分，正确给 1，否则给 0。已逐条检查 1920 个参考答案和 1920 个空答案的奖励。

使用 GRPO、LoRA rank 16、KL 系数 0.04、学习率 1e-5。每题抽样四次，训练生成上限 256 token，共 100 个优化步。每 25 步根据独立域内验证板上的奖励选 checkpoint，开发小集包含十二种题型各两道。完整域内验证在原来的 1193 道题上进行，对照模型为原始课程基座。正式三个游戏测试使用原始课程入口、温度 0 与生成上限 4096。Snake 只在检查点固定后评测。

## 复现

服务器组目录使用 `~/prml-pj/grpo-repo/topic2-vlm-games` 作为工作目录，`~/prml-pj/verified-grpo` 保存数据与结果。依赖沿用 03 的训练和评测环境，训练环境另安装 `msgspec==0.23.0`。需要之前课程项目生成的 `my-data` 和 `curriculum-v1/pool`，其来源见同目录 curriculum.md。

```bash
p="$HOME/prml-pj"
mkdir -p "$p/verified-grpo"
source "$p/.venv/bin/activate"
python training/grpo_data.py "$p/my-data" "$p/curriculum-v1/pool" "$p/verified-grpo/data"
```

通过 Slurm 在 train 分区对 `training/verified_grpo.sbatch` 依次执行 `train`、`dev`、`transfer`。参数 `base-dev` 可在另一张课程卡上并行验证基座。首次作业在初始化时发现缺少 msgspec，补装后正式训练从头开始。

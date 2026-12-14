# 新棋盘继续训练

目标是在额外合成的域内棋盘上继续训练，按 Sokoban 与 Maze 的留出验证准确率选模型。项目起点是已经导出并交付的第 1350 步主模型。课程基座、初次微调和导出步骤见同目录 README。

## 数据与训练

以下在课程组目录内的新实验目录执行，并将工作目录切换到本分支的 `topic2-vlm-games`。以下数据生成、训练和推理分别在 Slurm 分配的 CPU 或 GPU 作业内执行。训练使用主实验相同的虚拟环境。

```bash
export data="$HOME/prml-pj/my-data" exp="$HOME/prml-pj/refinement-v1"
mkdir -p "$exp"
export PYTHONHASHSEED=0 MPLBACKEND=Agg
python training/refinement.py dev "$data" "$exp/dev"
python generators/maze_py/gen.py --small 200 --medium 200 --large 200 --seed 20261214 --start-id 10000 --output "$data/fresh-maze"
python generators/sokoban/main.py --boards 900 --seed 20261214 --output "$data/fresh-sokoban"
python training/refinement.py train "$data" "$exp/sft"
export ROLE03_INITIAL_MODEL="$HOME/prml-pj/role03-runs/full/model" ROLE03_LEARNING_RATE=0.000035
sbatch -p train -t 04:00:00 -o "$exp/train-%j.log" training/role03.sbatch "$exp/sft" full "$exp/candidate"
```

新旧训练与验证的棋盘按完整状态指纹排重，新增样本另与官方排除清单比对。Sokoban 保留程序分析；Maze 路线题保留求解器路线，转弯数题保留路线、方向变化及总数。按种子随机抽取原训练集各游戏五分之一，连同新题训练一轮。此次实际新增 820 个 Sokoban 棋盘（3114 题）、596 个 Maze 棋盘（3576 题），复习旧题 2158 道，合计 8848 道。Sokoban 原生成器含单题超时机制，复跑时需核对实际生成数。

## 域内选模与终局评测

在评测环境中分别执行下列命令。dev 样本来自原来的 653 道 Sokoban 和 540 道 Maze 验证题，单独生成带文件哈希的清单。两次评测都使用同一份清单和官方推理评分程序。候选训练过程先用域内验证损失选出 checkpoint；在候选与原模型之间，用两个游戏准确率的算术平均值择优，平局保留原模型。选择结果写入文件以后才运行官方测试。

```bash
python evaluate.py --model "$HOME/prml-pj/role03-runs/full/model" --games sokoban maze --data-dir "$exp/dev" --output-dir "$exp" --run-name dev-original
python evaluate.py --model "$exp/candidate/model" --games sokoban maze --data-dir "$exp/dev" --output-dir "$exp" --run-name dev-candidate
python training/select_refinement.py "$exp" > "$exp/frozen.json"
```

如果候选获选，使用 `python evaluate.py --model "$exp/candidate/model" --output-dir "$exp" --run-name official-frozen` 完成三个游戏的完整评测。如果原模型获选，沿用其已经完成的同协议官方成绩。研究分支保留新旧模型的比较记录。

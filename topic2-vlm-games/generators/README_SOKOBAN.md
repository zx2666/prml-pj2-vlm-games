# Sokoban 数据构建与验证说明

## 1. 数据来源

本项目基于课程提供的 Sokoban Python 数据生成器构建训练集和验证集。

在原始生成器的基础上增加随机种子控制、生成配置记录、
数据统计、完整棋盘状态划分、独立答案验证及可复现性检查。

保留课程提供的测试集状态排除机制。

## 2. 数据规模

| 项目 | 数量 |
|---|---:|
| 随机种子 | 42 |
| 生成棋盘数 | 1650 |
| 不同棋盘状态数 | 1580 |
| 有效题目数 | 6586 |
| 生成失败题目数 | 14 |
| 题目生成成功率 | 99.79% |

### 棋盘尺寸分布

| 棋盘尺寸 | 数量 |
|---|---:|
| 5×5 | 550 |
| 8×8 | 550 |
| 12×12 | 550 |

### 题型分布

| 题型 | 难度 | 数量 | 占比 |
|---|---|---:|---:|
| Target Perception | Easy | 2475 | 37.58% |
| State Prediction | Medium | 2468 | 37.47% |
| Strategy Optimization | Hard | 1643 | 24.95% |

## 3. 数据划分

使用课程提供的 state_guard.state_key() 计算完整棋盘状态的
SHA-256 指纹，并按照不同棋盘状态进行划分。

同一棋盘状态下的所有问题均划分到同一个集合，
避免训练集与验证集之间的数据泄漏。

划分随机种子为42，验证集棋盘比例为10%。

| 数据集 | 不同棋盘状态数 | 题目数 |
|---|---:|---:|
| Train | 1422 | 5933 |
| Validation | 158 | 653 |
| Total | 1580 | 6586 |

训练集与验证集之间的完整棋盘状态重叠数为0。

## 4. 环境配置

实验环境为 Windows，Python 3.13.12。

```bash
python -m pip install numpy==2.4.4 Pillow==12.2.0 matplotlib==3.10.9
```

以下命令均在 topic2-vlm-games 目录下执行。

## 5. 数据生成

```bash
python -X utf8 generators/sokoban/main.py --boards 1650 --seed 42 --output my-data/sokoban-v1
```

输出目录必须为新目录或空目录。

## 6. 数据统计

```bash
python -X utf8 generators/analyze_sokoban.py
```

生成以下文件：

- statistics.txt：数据统计结果
- samples.json：真实问题样例
- meta.json：生成阶段记录的配置与规模信息

## 7. 训练集与验证集划分

```bash
python -X utf8 generators/split_by_state.py my-data/sokoban-v1/data.json --val-fraction 0.1
```

生成以下文件：

- train.json
- val.json
- split-report.json

该脚本同时支持课程规定的 Sokoban 和 Maze 状态格式。

## 8. 官方测试集排重

```bash
python -X utf8 generators/state_guard.py my-data/sokoban-v1/train.json
python -X utf8 generators/state_guard.py my-data/sokoban-v1/val.json
```

| 检查项目 | 重叠数量 |
|---|---:|
| Train / Validation | 0 |
| Train / Official Test | 0 |
| Validation / Official Test | 0 |

## 9. 独立答案验证

```bash
python -X utf8 generators/verify_sokoban.py
```

验证程序独立实现棋盘解析、移动模拟、曼哈顿距离计算、
BFS最短路径搜索以及答案一致性检查。

| 题号 | 验证方法 | 通过数量 |
|---|---|---:|
| Q1 | 玩家移动及推箱模拟 | 1643/1643 |
| Q2 | 箱子独立移动模拟 | 825/825 |
| Q3 | BFS最少移动步数 | 825/825 |
| Q4 | 玩家坐标检查 | 1650/1650 |
| Q5 | 曼哈顿距离计算 | 825/825 |
| Q6 | 路径合法性及最短性检查 | 818/818 |

全部6586道题均通过答案验证，通过率为100%。

验证报告保存在 verification-report.json。

## 10. 可复现性验证

使用相同环境、相同生成参数与随机种子重新生成数据。

```bash
python -X utf8 generators/sokoban/main.py --boards 1650 --seed 42 --output my-data/sokoban-v1-repro

python -X utf8 generators/split_by_state.py my-data/sokoban-v1-repro/data.json --val-fraction 0.1

python -X utf8 generators/check_reproducibility.py my-data/sokoban-v1 my-data/sokoban-v1-repro
```

对图片、棋盘状态、数据标注及相关生成配置文件进行
SHA-256逐字节一致性检查。

| 检查项目 | 结果 |
|---|---:|
| 原始文件数量 | 3307 |
| 重新生成文件数量 | 3307 |
| 不一致文件数量 | 0 |
| 一致率 | 100% |

以上结果在相同实验环境及项目路径下验证。

## 11. 训练数据使用说明

训练时使用 train.json，验证时使用 val.json。

图片及状态文件路径均相对于对应JSON文件所在目录解析。

主要字段如下：

| 字段 | 说明 |
|---|---|
| game_name | 游戏名称 |
| data_id | 样本编号 |
| image | 图片相对路径 |
| state | 完整棋盘状态相对路径 |
| question | 问题及选项文本 |
| options | 选项列表 |
| answer | 正确选项编号，从1开始 |
| analysis | 程序生成的分析过程 |
| qa_type | 问题类型 |
| qa_level | 问题难度 |
| plot_level | 棋盘难度 |

模型输入使用图片与问题文本。

完整棋盘状态用于数据划分、排重和验证。
训练过程中禁止使用官方测试集及其衍生数据，
禁止使用Snake及其相似游戏的训练数据。
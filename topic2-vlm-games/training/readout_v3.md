# V3 平衡配比：定位与计数图表共存

V1 证明定位迁移（head/food 46-53%）但计数崩塌（snake_len 1%）；V2 证明计数可修（18%）但挤掉定位（food 53→37）且 Sokoban 掉 3.2 点。V3 在同一训练里保留两族图表：**2,000 张 V1 风格稀疏多色定位图 + 1,000 张 V2 风格密集连通计数图（2:1）**，计数措辞与高数量区间沿用 V2，随机画风两种图共用。域内游戏问答、LoRA 配置、选模规则与 V1/V2 完全一致。

## 预注册判定

- 选模：v3 候选 vs V1 模型，1,193 题域内验证平均准确率，平局保留 V1。
- 主判定：Snake 的 snake_len ≥ 16/100 且 head_pos 与 food_pos 均 ≥ 40/100（两项能力同时成立）。
- 安全线：域内平均准确率下降 > 2 个百分点保留 V1。
- Snake 总分在 checkpoint 冻结后才评测。

## 复现

服务器 `~/prml-pj/gridreadout-v3-repo` 为本分支检出，`~/prml-pj/gridreadout-v3` 为实验目录。prepare 单独在登录节点跑（数据目录不存在时），然后提交：

```bash
python training/grid_readout_v3.py ~/prml-pj/my-data ~/prml-pj/gridreadout-v3/data
sbatch --parsable -o ~/prml-pj/gridreadout-v3/pipeline-%j.log training/readout_v3.sbatch all
```

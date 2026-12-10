# PRML 项目文献调研：VLM 玩网格游戏（Sokoban / Maze → Snake）的感知、状态预测与策略优化

> 核验方式：每篇均用 `web_search` 找到候选，再用 `web_fetch` 打开 arXiv abs 页 / PMLR 官方页，逐字核对标题、作者、年份与摘要。下文"证据句"均为实际打开页面上的摘要原文。

---

## 主选 1 ｜GridProbe：把"看见"和"规划"拆开诊断，且证明只修感知就能零样本迁移

**全标题**：Lost in the Grid: Where Multimodal LLMs Fail Between Seeing and Planning
**作者**：Luoxi Zhang, Tianyi Tan, Jiawei Liu, et al.（共 6 人：Luoxi Zhang, Tianyi Tan, Jiawei Liu, Xingyu Zeng, Min Yang, Shiwen Ni）
**arXiv**：2611.34152（v1，2026-11-25 提交）｜DOI: 10.48550/arXiv.2611.34152
**发表场所**：arXiv 预印本（cs.CV），截至核验未见会议接收
**核验链接**：https://arxiv.org/abs/2611.34152

**证据句（摘要原文）**：
> "On Sokoban, GridProbe pairs end-to-end solving with four probes (recognition, localization, single-step prediction, and state tracking) and gives every board both as an image and as an equivalent text grid."

**方法核心**：
1. 提出 GridProbe 诊断基准，把"端到端成功率"拆成四层探针：棋盘元素识别（recognition）、网格坐标定位（localization）、单步状态预测（single-step prediction）、多步状态追踪（state tracking），从而定位失败发生在"视觉感知"还是"规则应用/多步规划"。
2. 每个棋盘同时给出**图像版**与**等价文本网格版**，构成同一状态的双模态对照，可直接测量"视觉税"（同模型图像输入相对文本输入的掉分）。
3. 在 Sokoban 与一个迷宫游戏上评测 7 个 MLLM（闭源 + 开源），并做**定向微调验证诊断**：只微调"感知受限"模型的视觉模块（board reading），看能否只靠修感知提升下游交互成功率。
4. 关键设计：用微调结果反向证伪诊断——若诊断说瓶颈在感知，则只训感知就应有效；若瓶颈在规则，同样数据应无效。

**关键实验结论（带数字）**：
- 闭源模型瓶颈在**多步规划**，开源模型瓶颈在**规则应用或视觉网格索引**（数行列）；两类模型端到端成功率相近，但瓶颈完全不同。
- "Planning failures also hide perception failures"：当规划变简单时，同一模型的视觉代价从 **7.6 分升到 37.7 分**（越大说明此前被规划难度掩盖的感知缺陷越严重）。
- 只微调感知受限模型的视觉模块，交互式 Sokoban 成功率 **5.8% → 20.4%（3.5 倍）**。
- 该微调**零样本迁移到未见过的迷宫游戏**：单轮成功率 **13.8% → 67.1%**。
- 反向对照：同样的数据对"规则受限"模型无效；用 solver 解（动作序列）做训练**没有任何增益**。

**主要局限**：
1. 仅 Sokoban + 迷宫两个域、7 个模型，域外只有迷宫一个游戏，"跨游戏"证据面窄，Snake 这类连续体/自碰撞规则未覆盖。
2. 预印本，未经同行评审；微调只动视觉模块，未与全参 SFT / LoRA 全模块微调做等算力对比。
3. 探针本身需要精确的网格坐标标注与文本网格序列化，对非离散网格环境（如像素级连续控制）不易直接套用。

**与本项目的关联**：
这是与本项目**最贴近**的一篇：同样是 Sokoban + Maze、同样关心"感知 / 状态预测 / 策略"三分法，并且给出了"训练哪个模块 → 能否零样本迁移到未见游戏"的因果证据链。可直接支撑我们报告的**核心论点**——小 VLM 在域外游戏（Snake）上的失败应归因到具体阶段，而非笼统说"能力不足"；也支撑"只做感知层 SFT 可能比全参 SFT 更划算"的实验设计假设。

---

## 主选 2 ｜lmgame-Bench：游戏作为 LLM 评测场，且单游戏 RL 能迁移到未见游戏

**全标题**：lmgame-Bench: How Good are LLMs at Playing Games?
**作者**：Lanxiang Hu, Mingjia Huo, Yuxuan Zhang, et al.（共 9 人，含 Eric P. Xing, Ion Stoica, Hao Zhang）
**arXiv**：2505.15146（v2，2025-06-03）
**发表场所**：**ICLR 2026**（The Fourteenth International Conference on Learning Representations；OpenReview id `qeziG97WUZ`）
**核验链接**：https://arxiv.org/abs/2505.15146 ｜ 会议页：https://iclr.cc/virtual/2026/poster/10007223

**证据句（摘要原文）**：
> "More interestingly, performing reinforcement learning on a single game from lmgame-Bench transfers both to unseen games and to external planning tasks."

**方法核心**：
1. 指出"把 LLM 直接丢进游戏"无法构成有效评测的三个原因：视觉感知脆弱、prompt 敏感、训练数据污染；据此构建 lmgame-Bench。
2. 覆盖 6 款游戏、三类玩法：platformer（Super Mario Bros）、puzzle（Sokoban / Tetris / 2048 / Candy Crush）、narrative（Ace Attorney）；统一为 Gym 风格 API，统一状态/动作空间与奖励定义（progression reward vs long-horizon reward）。
3. 配"游戏外挂"脚手架：perception 模块把网格游戏画面转成符号表（如 "Box at (2,3)"）、memory 模块（短期记忆 + 反思）、reasoning 模块（可选长 CoT）；并用 DSPy + SIMBA 做 prompt 标准化以压低方差。
4. 训练侧：在单款游戏上用 RL 后训练 Qwen2.5-7B-Instruct，检验跨游戏与跨任务的迁移。

**关键实验结论（带数字）**：
- 评测 **13 个前沿模型 × 6 款游戏**；o3 与 o1 在所有游戏上取得前二。
- 无脚手架时，**40% 的游戏对局跑不赢随机动作基线**；**超过四分之三的模型在 Sokoban 与 Ace Attorney 上经常得 0 分**。
- 开启脚手架后，**86.7% 的对局超过随机基线**，且配对 t 检验在 Candy Crush / 2048 / Tetris / Ace Attorney / Sokoban 上显著更优。
- DSPy 标准化 prompt 使 2048 上不同初始化之间的性能方差降低 **33.8%–63.5%**。
- 相关性分析：Sokoban、Tetris 这类长程游戏与**数学/代码**基准更相关，Ace Attorney 与语言类基准更相关——说明每款游戏探测的是不同能力组合。
- 单游戏 RL 迁移：在 Sokoban 上训练后，Sokoban 各变体提升 **+2–56%**，Blocksworld 规划任务 **+3–7%**，WebShop **≈+6%**，并观察到对 Tetris 的零样本提升（该组具体增益见论文 §3.3 及官方工程博客对同一实验的复现说明）。

**主要局限**：
1. 强依赖手工 perception 脚手架（网格转符号表），这等于**把"感知"这一最难的环节外包**了；因此它测的更接近"给定干净状态后的规划能力"，而非端到端 VLM 感知。
2. 游戏均为公开经典游戏，虽做了污染检测（Super Mario 视觉级、Ace Attorney 文本级），但 Sokoban/Tetris 的解法先验仍可能泄漏。
3. 部分可观测游戏（Super Mario）方差大、成本高；模型集合以闭源大模型为主，对 3B 级小模型的分辨力未单独报告。

**与本项目的关联**：
支撑两点：(1) 我们报告的"零样本 Snake 表现接近随机"并非异常，而是无脚手架条件下 LLM/VLM 玩游戏的**普遍现象**（40% 跑不赢随机），因此必须报告相对基线的差值而非绝对分数；(2) 它提供了"单游戏训练 → 未见游戏迁移"的**正向证据**，正好与我们"在 Sokoban/Maze 上 SFT → 零样本 Snake"的设置形成对照，可用于讨论迁移在什么条件下才发生（有脚手架/有反思 vs 纯像素端到端）。

---

## 主选 3 ｜MET-Bench：状态追踪中"文本 ≫ 图像"，缺陷在视觉推理而非感知，且 RL 收益不跨模态

**全标题**：MET-Bench: Multimodal Entity Tracking for Evaluating the Limitations of Vision-Language and Reasoning Models
**作者**：Vanya Cohen, Raymond Mooney（仅两位作者，无 et al.；UT Austin）
**arXiv**：2502.10886（v3，2026-06-12）
**发表场所**：**ICML 2026**（arXiv Comments 标注 "ICML 2026"）
**核验链接**：https://arxiv.org/abs/2502.10886 ｜ 全文：https://arxiv.org/html/2502.10886v3

**证据句（摘要原文）**：
> "Our findings reveal a significant performance gap between text-based and image-based entity tracking. We empirically show this discrepancy primarily stems from deficits in visual reasoning rather than perception."

**方法核心**：
1. 把"实体状态追踪"（entity state tracking）形式化为序列状态估计：给定初始状态 S₀ 与动作序列 a₁…a_T，预测终态 S_T；这是世界模型的核心组件，也是本项目"状态预测"一类问题的标准形式。
2. 三个域：**Chess**（FEN 初始态 + UCI 走子或走子图像，输出终局 FEN）、**Shell Game**（三杯猜球，文本 swap 或图像 swap）、**Minecraft**（文本/图像状态 + 文本动作，四选一预测下一状态）。
3. 关键控制：初始态与终态都用**文本**表示，只把"中间动作"在文本与图像之间切换，从而把"感知失败"与"状态更新推理失败"分离。
4. 对开源 VLM（Gemma 3 4B IT）用 GRPO 做 RL 微调，检验同模态内提升能否跨模态迁移。

**关键实验结论（带数字）**：
- Chess 零样本，10 步序列：GPT-4o 文本 **91.6** vs 图像 **76.0**；LLaMA-4 Maverick **86.7 vs 51.1**；Claude 3.7 Sonnet **96.1 vs 70.2**；Gemini-2.5-Flash **91.0 vs 66.9**。参照基线"直接猜开局棋盘"= **74.9**，即多个模型的图像条件已跌到基线附近。
- CoT 可部分补救但不稳定：Claude 3.7 Sonnet + CoT 图像条件达 **96.2**，而 GPT-4.1-nano 反而从 77.5 掉到 **34.6**。
- Shell Game：图像动作条件下，除 Gemini 2.5 Pro 外**所有模型在 20 步时精度退化到随机猜**。
- 归因实验：差距主要来自**视觉推理**而非感知（动作图像经过视觉 prompt 工程，感知本身准确率很高）。
- GRPO 训练 Gemma 3 4B IT：**同模态内显著提升，但跨输入模态不能稳健迁移**；只对终态做 SFT 不能泛化，必须先生成中间推理。

**主要局限**：
1. 任务被刻意简化（棋盘/三杯/Minecraft 四选一），状态空间远小于真实游戏；Chess 的 FEN 输出格式本身对模型是额外负担。
2. 只对单一开源模型（Gemma 3 4B IT）做 RL，未覆盖 Qwen-VL 系列；"不跨模态迁移"的结论强度受此限制。
3. 各方法的 95% CI 报告较全，但序列长度上限为 10/20 步，未触及 Snake 这类需要数十步信用分配的长程场景。

**与本项目的关联**：
直接为"**状态预测**"这一能力维度提供可引用的量化证据：VLM 在"看到动作 → 更新内部状态"上存在系统性缺陷，且该缺陷**不是感知问题而是视觉推理问题**。这正好解释为什么在我们的 Snake 零样本评测中，模型可能"看得见蛇和食物却算不对下一步身体位置"；同时其"RL 增益不跨模态迁移"的结论，为我们讨论"Sokoban/Maze 上的 SFT 为何不一定迁移到 Snake"提供了机制层面的旁证。

---

## 三篇如何拼成报告的论证链

| 报告论点 | 支撑论文 | 具体证据 |
|---|---|---|
| 小模型端到端玩网格游戏接近随机是常态，需报告相对基线差值 | lmgame-Bench | 无脚手架 40% 对局跑不赢随机；>3/4 模型在 Sokoban 得 0 分 |
| 失败必须分阶段归因（感知 / 状态 / 规划），不能笼统说"能力不足" | GridProbe | 同成功率下瓶颈分别是规划 vs 规则 vs 网格索引；视觉代价 7.6→37.7 |
| "状态预测"是独立且薄弱的环节 | MET-Bench | Chess 图像动作普遍掉 20+ 分；Shell Game 20 步退化到随机 |
| 单游戏训练可以迁移，但迁移有强条件 | lmgame-Bench（正例）、MET-Bench（反例） | RL 迁移到 Blocksworld +3–7%；但跨模态不迁移 |
| 只修感知模块可能带来跨游戏零样本收益 | GridProbe | 5.8%→20.4%；未见迷宫 13.8%→67.1% |

---

## 备选 2 篇

1. **Seeing Without Understanding: Disentangling Perception, Reasoning, and Simulation in VLM Gameplay**
   Dingyang Jin, Jiawei He, Calvin Lo, Steven Hu, Ryan Rad. ICML 2026, PMLR 306:53846–53870.
   链接：https://proceedings.mlr.press/v306/jin26a.html
   一句话理由：同样做"感知 / 规则 / 模拟"三段拆解，给出**模拟鸿沟**（预测未来状态比核验已见状态最多掉 **27 分**）与"感知—推理解离"（复杂约束下最强模型推理准确率封顶 **75%**），可作为 MET-Bench 的强化替代，尤其适合支撑"状态预测"章节。

2. **Learn the Ropes, Then Trust the Wins: Self-imitation with Progressive Exploration for Agentic Reinforcement Learning (SPEAR)**
   Yulei Qin, Xiaoyu Tan, Zhengbao He, et al. arXiv:2509.22601（2025）。
   链接：https://arxiv.org/abs/2509.22601
   一句话理由：其 Sokoban 实验**直接使用 Qwen2.5-VL-3B-Instruct 作为 agent**（Table 5 报告成功率），是我们"同款模型 + 同款环境"的训练侧参照，可用于说明该规模模型在 Sokoban 上经 RL 后可达到的水平上界。

---

## BibTeX（可直接粘贴进 .bib）

```bibtex
@article{zhang2026lost,
  title   = {Lost in the Grid: Where Multimodal {LLMs} Fail Between Seeing and Planning},
  author  = {Zhang, Luoxi and Tan, Tianyi and Liu, Jiawei and Zeng, Xingyu and Yang, Min and Ni, Shiwen},
  journal = {arXiv preprint arXiv:2611.34152},
  year    = {2026},
  eprint  = {2611.34152},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CV},
  doi     = {10.48550/arXiv.2611.34152},
  url     = {https://arxiv.org/abs/2611.34152}
}

@inproceedings{hu2026lmgame,
  title     = {lmgame-Bench: How Good are {LLMs} at Playing Games?},
  author    = {Hu, Lanxiang and Huo, Mingjia and Zhang, Yuxuan and Yu, Haoyang and Xing, Eric P. and Stoica, Ion and Rosing, Tajana and Jin, Haojian and Zhang, Hao},
  booktitle = {The Fourteenth International Conference on Learning Representations (ICLR)},
  year      = {2026},
  eprint    = {2505.15146},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI},
  url       = {https://openreview.net/forum?id=qeziG97WUZ}
}

@inproceedings{cohen2026metbench,
  title     = {{MET-Bench}: Multimodal Entity Tracking for Evaluating the Limitations of Vision-Language and Reasoning Models},
  author    = {Cohen, Vanya and Mooney, Raymond},
  booktitle = {Proceedings of the 43rd International Conference on Machine Learning (ICML)},
  series    = {Proceedings of Machine Learning Research},
  volume    = {306},
  year      = {2026},
  eprint    = {2502.10886},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url       = {https://arxiv.org/abs/2502.10886}
}

@inproceedings{jin2026seeing,
  title     = {Seeing Without Understanding: Disentangling Perception, Reasoning, and Simulation in {VLM} Gameplay},
  author    = {Jin, Dingyang and He, Jiawei and Lo, Calvin and Hu, Steven and Rad, Ryan},
  booktitle = {Proceedings of the 43rd International Conference on Machine Learning (ICML)},
  series    = {Proceedings of Machine Learning Research},
  volume    = {306},
  pages     = {53846--53870},
  year      = {2026},
  url       = {https://proceedings.mlr.press/v306/jin26a.html}
}

@article{qin2025spear,
  title   = {Learn the Ropes, Then Trust the Wins: Self-imitation with Progressive Exploration for Agentic Reinforcement Learning},
  author  = {Qin, Yulei and Tan, Xiaoyu and He, Zhengbao and Li, Gang and Lin, Haojia and Li, Zongyi and Xu, Zihan and Shi, Yuchen and Cai, Siqi and Rui, Renting and Cai, Shaofei and Cai, Yuzheng and Zhang, Xuan and Ye, Sheng and Li, Ke and Sun, Xing},
  journal = {arXiv preprint arXiv:2509.22601},
  year    = {2025},
  eprint  = {2509.22601},
  archivePrefix = {arXiv},
  primaryClass  = {cs.LG},
  doi     = {10.48550/arXiv.2509.22601},
  url     = {https://arxiv.org/abs/2509.22601}
}
```

# PR #2（Sokoban v1）审阅记录 —— 02 侧

审阅对象：`zx2666/prml-pj2-vlm-games` PR #2（分支 `role01/sokoban-data-split`，head `406df5d8`）
方法：不 clone（沙箱内 SSH 只有约 16 KB/s），通过 HTTPS 单文件下载 `data.json` / `train.json` / `val.json` /
`meta.json` / 各报告 / 2 个 `states` / 3 张图片，再与本地官方测试集 `test_data/` 交叉核对。
脚本：`_pr2/`（本地临时目录，不入库）。

## 一、结论

**数据可用，与官方测试集同分布，训练/验证无泄漏**。可以进 03 的混合训练，不需要返工。
需要 01 处理的只有：冗余棋盘、数据交付方式、报告里两个数字的口径说明。

## 二、逐项核对（✔ = 我独立核过，不是只看他的报告）

| 项目 | 官方测试集 | 01 的 sokoban-v1 | 结论 |
|---|---|---|---|
| 字段 | 13 个 | 13 个，名称完全一致 | ✔ 同构 |
| 题型/难度映射 | q1/q2 State Prediction·Medium、q3/q6 Strategy Optimization·Hard、q4/q5 Target Perception·Easy | 完全一致 | ✔ |
| `question_description` | 6 种固定文案 | 6 种逐字一致 | ✔ |
| 题干与分析格式 | "Player moves from … (box moves …)" 句式 | 同句式、同收尾 "The option number is N." | ✔ |
| 坐标约定 | 题干写 `(y, x)`（矩阵行列） | 同 | ✔ 用官方 `board_00001` 的 state 反推确认 |
| q1 移动模拟 | 箱子当障碍，不推 | 同样不推（官方 125 条 q1 里 0 条推箱，新数据 1643 条里 0 条） | ✔ 比例也对得上（"in the way" 82% vs 80%） |
| 图片尺寸 | 5×5→360、8×8→552、12×12→808 | 完全一致 | ✔ |
| 图片风格 | 砖墙贴图 + 小人 + 绿 X + 棕 X 箱 + 坐标标签 | 肉眼无差别（`_pr2/cmp_sokoban_5x5.png`） | ✔ |
| `plot_level` | Easy=5×5、Medium=8×8、Hard=12×12 | 同（各 550 盘） | ✔ |
| 状态文件 | `grid/grid_size/player/boxes/targets/symbols` | 逐字段一致 | ✔ |
| 盘面构成 | 6 题 63 盘、2 题 62 盘、1 题 1 盘 | 6 题 818、2 题 818、1 题 7 | ✔ 比例同（约 1:1:0.008） |
| 缺 `options` 行 | 0 | 0 | ✔（Maze 那边 qa4 是 84 条缺，别混） |
| 排重 | 与官方 0 重叠 | 他自己报告 0，我抽查的指纹也 0 | ✔ |
| 切分泄漏 | — | 47 组重复状态，**0 组跨 train/val** | ✔ 切分 key 用的是内容哈希，不是文件路径 |
| 答案正确性 | — | 独立 BFS 校验器（不 import 生成器代码）+ 我手撸模拟复算 q1 对上 | ✔ 可信 |

## 三、需要改的三件事（按优先级）

### 1. 70 个棋盘是重复的（4.2%）

`meta.json` 里 `unique_states 1580 < 1650 盘`。我用 GitHub tree API 取全部 blob sha 核对：
states 与 images 各 1650 个文件，**唯一 1580 个，重复 47 组、多出 70 个棋盘**（例如
`board_00141 / 00249 / 01227 / 01347` 四个盘文件逐字节相同）。

- 不构成泄漏：47 组全部落在同一侧（train 112 盘、val 5 盘），已验证。
- 但等于 4% 算力花在重复样本上；`generate` 阶段应该对 `state_key` 去重后再判定"够了没有"，
  否则 `--boards 1650` 实际只出 1580 个有效盘。
- 建议：生成时维护 `seen_keys`，重复就重采；或者生成后去重再统计。

### 2. 14 条题型生成失败（0.21%）

`failed_questions.json` 记了 7 条 "No reachable end position"（缺 q6）+ 7 条 "Player cannot move"（缺 q1~q3/q5/q6，只剩 q4）。
官方 126 盘里也有 2 盘玩家完全动不了（1.6%），所以**不算分布外**，但两点要说明：

- 官方 503 题里没有"5 题盘"这种形态（只有 6 题/2 题/1 题），他这 7 个 5 题盘是独有的；
- 失败清单每个盘只记了一条原因，实际那 7 个"玩家不能动"的盘是 5 道题一起失败，日志口径容易误导。

不影响训练，改报告说明即可。

### 3. `split-report.json` 的盘数口径

报告写 "Train 1422 盘 / Val 158 盘"（按去重后的状态数算，正好 1580），
但 `train.json` 里实际有 1489 个不同 state 路径、`val.json` 161 个（含重复盘）。
两个数都对，只是口径不同，报告里加一句"1422/158 指去重后的唯一状态数"就不会有人来问。

## 四、数据交付（这条要 01 拍板）

现状：`data.json` 10.1 MB、1650 张图约 150 MB，都在 `my-data/`，被 `.gitignore` 挡着，
clone 下来只有脚本。而且图片已经在 git 历史里了（仓库 142 MB），
**再生成一版 v2 提交一次，仓库就到 290 MB**，以后每次重新生成都会翻倍。

建议（按偏好排序）：

1. 打 zip（`data.json + train.json + val.json + images/ + states/`，约 40–60 MB 压缩后）放 GitHub Release 或共享盘，给固定 URL / 路径；
2. 或者放服务器固定目录（`~/prml/topic2/data/sokoban-v1/`），03 直接读；
3. 如果一定要进 git，用 Git LFS，并把历史里的图片迁走（`git lfs migrate`），不要裸提交。

另外：打包时顺手把 `reproducibility-report.json` 和 `audit-*.txt` 一起放进去，评审要看"跑得出来"。

## 五、关于"是不是传太大超时了"

不是。他的 PR 是**推成功了的**：PR #2 开着（3318 个文件、+537551 行），远端分支 head `406df5d8` 能读到。
我这边慢是因为沙箱 SSH 被拦后走 git 隧道的吞吐只有 16 KB/s；换 HTTPS 单文件下载是 **1.2 MB/s**
（10 MB 的 `data.json` 用 8 秒）。所以：

- 我方：以后拉他的文本文件一律用 `raw.githubusercontent.com`；要整仓再考虑 HTTPS clone。
- 他方：仓库别放图片，理由见第四节（142 MB 里绝大部分是 PNG）。

## 六、给 03 的提醒

- 用 `train.json` / `val.json`，路径相对 JSON 所在目录解析，别用 `data.json` 直接训（会有验证集信息）。
- 他有 70 个重复盘，训练时如果按盘采样会轻微重复加权，影响可忽略。
- 他的 5 题盘没有 q6，别写死"每盘 6 题"的断言。

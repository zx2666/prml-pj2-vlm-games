# 数据放服务器：固定目录约定

> 结论先说：**推荐在服务器上重新生成，不传文件**。种子固定，生成出来的东西和我这边逐字节相同，
> 46.6 MB 的传输就这么省掉了。下面三条命令跑完，`sha256` 和文末四个值对上就算对。

## 0. 必须在服务器上自己跑一遍（不是可选步骤）

数据不在 git 里，服务器上**没有现成的一份**。所以每个人（至少 03 的训练账号）都要在服务器上
用同一个种子跑一次生成：

```bash
--seed 20251210
```

这一步不能省，原因有三：

1. **仓库里只有生成器，没有图**。不跑 `gen.py`，`my-data/maze-train/` 就是空的，训练直接报找不到文件。
2. **不能手工拷别人的**。拷贝容易漏文件、改路径、版本对不上；用同一个 seed 现场生成，出来的
   `data.json` 和 900 张图与我这边逐字节相同，用 sha256 一验就知道对不对。
3. **种子就是数据版本**。`20251210` 这一串写进报告和训练日志，别人复现时只要跑这一条就能拿到同一份数据；
   换 seed 等于换数据集，必须重新报。

跑完先自查，再进训练：

```bash
cd ~/prml-pj/my-data/maze-train
sha256sum data.json train.json val.json      # 对文末的表
python ~/prml-pj/code/topic2-vlm-games/generators/maze_py/acceptance.py   # 8 项全过，退出码 0
```

两项都过，才算"服务器上的数据就绪"；任何一项不过，先别启动训练。

## 1. 固定路径（全员一致）

```
$HOME/prml-pj/                                  # 服务器上的项目根
├── prml-pj2-vlm-games/ 或 topic2-vlm-games/    # 仓库（看你 clone 成什么名）
└── my-data/maze-train/                         # ← 数据放这里
    ├── data.json  data_textgrid.json
    ├── train.json  val.json  split-report.json
    ├── meta.json  guard.json
    ├── images/     # 900 张 PNG
    └── states/     # 900 个 JSON
```

每个队员在自己账号下放同一相对路径即可；03 的训练配置只写相对路径 `my-data/maze-train/train.json`，
换机器、换账号都不用改配置。**不要**放进 git（仓库只放生成器）。

## 2. 服务器上生成（推荐，约 1 分钟）

```bash
cd ~/prml-pj
git clone https://github.com/zx2666/prml-pj2-vlm-games.git code   # 已有就直接 git pull
python -m pip install -r code/topic2-vlm-games/requirements-generation.txt   # numpy / Pillow / matplotlib
cd code/topic2-vlm-games/generators/maze_py

python gen.py --output ~/prml-pj/my-data/maze-train \
              --small 300 --medium 300 --large 300 --seed 20251210 --text-grid
python ../split_by_state.py ~/prml-pj/my-data/maze-train/data.json --val-fraction 0.1
python acceptance.py          # 8 项检查，全过则退出码 0
```

`--text-grid` 会多产一份 `data_textgrid.json`（H2 配对实验用），不要就删掉这个参数。

## 3. 怎么确认"和我这边完全一样"

```bash
cd ~/prml-pj/my-data/maze-train && sha256sum data.json data_textgrid.json train.json val.json
```

| 文件 | 字节数 | sha256 |
|---|---|---|
| `data.json` | 12107586 | `c7eb53041af8321de637bd565d9068a05d0b8dd2d0cecf61fd251270783c32f9` |
| `data_textgrid.json` | 14593386 | `02ba9c17340e63927a82950229c9442cc549358a228c22c00f25e5f7f0d269a6` |
| `train.json` | 11039658 | `5f513237c5df60f2f4f6a6da6a7704daaf1818513ac2b1a8b52f15f2cc15a090` |
| `val.json` | 1177435 | `4ca1f940b35dce13a1217bfadf6fbd0f7e0ffc06b324a38ef9e2323f0bf56631` |

四个值全对 = 数据逐字节相同。只对 `data.json` 的话，说明图可能没重生成（旧版渲染）；
只对 `train.json`/`val.json` 的话，说明切分的 seed 被改了。

## 4. 备选：直接传包

```bash
# 本地（Windows）
Compress-Archive my-data\maze-train my-data\maze-train.zip
scp -P 20018 my-data\maze-train.zip g36@180.163.52.129:~/prml-pj/my-data/
# 服务器
cd ~/prml-pj/my-data && unzip -q maze-train.zip
```

46.6 MB 在课程服务器那条网线上约 50 分钟（实测隧道只有 16 KB/s），所以只在"服务器装不了依赖/拉不了仓库"时才用。

## 5. 03 接数据时注意

- 用 `train.json` / `val.json`，不要用 `data.json`（后者没切分）。
- 图片路径是相对数据集根的 `images/image_00000.png`，加载时拼 `data_dir / sample["image"]`，和官方 `evaluation/infer.py` 一致。
- 不要写死"每盘 6 题"：Maze 是 6 题，Sokoban 官方有 6 题盘、2 题盘、1 题盘。
- `data_textgrid.json` 的 qa4（找路径）**没有 `options` 键**，和图像版一样，读的时候用 `sample.get("options") or []`。

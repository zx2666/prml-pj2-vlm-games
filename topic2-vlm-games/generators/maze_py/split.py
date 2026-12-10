"""按棋盘（完整状态）切分训练/验证集。

为什么要按棋盘切分
------------------
一个棋盘的 6 道题共用同一张图与同一个 state。若按题目随机切分，同一张图会同时出现在
训练集和验证集里，验证集指标会被高估（不是"泛化"而是"记忆"）。所以这里以 state 文件为
最小切分单位：同一个棋盘的所有题目只能落在同一侧。

用法
----
    python split.py --data ../../my-data/maze-train [--val-ratio 0.1] [--seed 7]

产出（都写在 --data 目录下）
---------------------------
    train.json / val.json   题目列表（字段与 data.json 完全一致，路径相对数据集根目录）
    split.json              切分明细：哪些 state 在训练侧、哪些在验证侧，以及统计

下游训练脚本只要把"数据集根目录 + train.json/val.json"作为输入即可，无需拷贝图片。
"""

from __future__ import annotations

import argparse
import json
import os
import random
from collections import Counter


def _load(data_path: str) -> list[dict]:
    with open(data_path, "r", encoding="utf-8") as fh:
        rows = json.load(fh)
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{data_path} 不是非空 JSON 列表")
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="按完整状态切分 Maze 训练/验证集")
    ap.add_argument("--data", required=True, help="包含 data.json 的数据集目录")
    ap.add_argument("--val-ratio", type=float, default=0.1, help="验证集棋盘占比，默认 0.1")
    ap.add_argument("--seed", type=int, default=7, help="切分随机种子")
    ap.add_argument("--min-val-boards", type=int, default=3, help="验证集至少多少个棋盘")
    args = ap.parse_args(argv)

    root = os.path.abspath(args.data)
    rows = _load(os.path.join(root, "data.json"))

    by_state: dict[str, list[dict]] = {}
    for r in rows:
        by_state.setdefault(r["state"], []).append(r)

    # 每个棋盘必须恰好 6 道题（qa1..qa6），否则说明生成环节出了问题
    for state, items in by_state.items():
        ids = sorted(i["question_id"] for i in items)
        if ids != [1, 2, 3, 4, 5, 6]:
            raise ValueError(f"{state}: 题目不是完整的 6 道，而是 {ids}")

    boards = sorted(by_state)
    rng = random.Random(args.seed)
    rng.shuffle(boards)

    # 按 plot_level（= 迷宫尺寸）分层，保证验证集三种难度都有覆盖
    groups: dict[str, list[str]] = {}
    for state in boards:
        groups.setdefault(by_state[state][0]["plot_level"], []).append(state)

    val_boards: list[str] = []
    train_boards: list[str] = []
    for level in sorted(groups):
        grp = groups[level]
        n_val_lv = max(1, int(round(len(grp) * args.val_ratio)))
        n_val_lv = min(n_val_lv, max(1, len(grp) - 1))
        val_boards.extend(grp[:n_val_lv])
        train_boards.extend(grp[n_val_lv:])

    assert not (set(val_boards) & set(train_boards)), "切分出现重叠"

    def dump(name: str, subset: list[str]) -> int:
        items = [item for state in subset for item in by_state[state]]
        with open(os.path.join(root, name), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(items, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        return len(items)

    n_train = dump("train.json", train_boards)
    n_val_items = dump("val.json", val_boards)

    def stat(subset: list[str]) -> dict:
        items = [i for s in subset for i in by_state[s]]
        return {
            "boards": len(subset),
            "items": len(items),
            "by_qa_type": dict(Counter(i["qa_type"] for i in items)),
            "by_qa_level": dict(Counter(i["qa_level"] for i in items)),
            "by_plot_level": dict(Counter(i["plot_level"] for i in items)),
        }

    split = {
        "seed": args.seed,
        "val_ratio": args.val_ratio,
        "rule": "按 state 文件切分：一个棋盘的 6 道题只会出现在同一侧",
        "train": {"stats": stat(train_boards), "states": train_boards},
        "val": {"stats": stat(val_boards), "states": val_boards},
        "source_data_json_sha256": __import__("hashlib").sha256(
            open(os.path.join(root, "data.json"), "rb").read()).hexdigest(),
    }
    with open(os.path.join(root, "split.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(split, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print(f"棋盘 {len(boards)} 个，题目 {len(rows)} 条")
    print(f"  训练: {n_train} 条 / {len(train_boards)} 棋盘  {stat(train_boards)['by_plot_level']}")
    print(f"  验证: {n_val_items} 条 / {len(val_boards)} 棋盘  {stat(val_boards)['by_plot_level']}")
    print(f"  题目类型: {dict(Counter(r['qa_type'] for r in rows))}")
    print(f"  输出: {os.path.join(root, 'train.json')} / val.json / split.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

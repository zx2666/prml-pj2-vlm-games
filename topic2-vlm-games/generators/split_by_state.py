import json
import argparse
from collections import defaultdict
import random
from pathlib import Path

from state_guard import state_key

parser = argparse.ArgumentParser(description="按棋盘状态划分训练集和验证集")
parser.add_argument("data", type=Path, help="生成器输出的 data.json")
parser.add_argument("--val-fraction", type=float, default=0.2, help="验证集棋盘比例")
args = parser.parse_args()

if not 0 < args.val_fraction < 1:
    parser.error("验证集比例必须大于 0 且小于 1")

data_path = args.data

rows = json.loads(data_path.read_text(encoding="utf-8"))

questions_per_board = defaultdict(list)

for row in rows:
    state_path = data_path.parent / row["state"]
    state = json.loads(state_path.read_text(encoding="utf-8"))
    board_key = state_key(row["game_name"], state)
    questions_per_board[board_key].append(row)

board_keys = sorted(questions_per_board)
if len(board_keys) < 2:
    raise ValueError("至少需要两个不同的棋盘状态")

random.Random(42).shuffle(board_keys)

val_count = min(len(board_keys) - 1, max(1, round(len(board_keys) * args.val_fraction)))
val_keys = set(board_keys[:val_count])
train_keys = set(board_keys[val_count:])

train_rows = []
val_rows = []

for board_key, questions in questions_per_board.items():
    if board_key in val_keys:
        val_rows.extend(questions)
    else:
        train_rows.extend(questions)

print(f"训练集：{len(train_keys)} 个棋盘，{len(train_rows)} 道题")
print(f"验证集：{len(val_keys)} 个棋盘，{len(val_rows)} 道题")
print(f"训练集与验证集重叠棋盘数：{len(train_keys & val_keys)}")

for filename, split_rows in (("train.json", train_rows), ("val.json", val_rows)):
    output_path = data_path.parent / filename
    content = json.dumps(split_rows, ensure_ascii=False, indent=2)
    output_path.write_text(content + "\n", encoding="utf-8")
    print(f"已保存：{output_path}")

    report = {
    "seed": 42,
    "val_board_fraction": args.val_fraction,
    "train": {"boards": len(train_keys), "questions": len(train_rows)},
    "val": {"boards": len(val_keys), "questions": len(val_rows)},
    "train_val_overlap_boards": len(train_keys & val_keys),
}

report_path = data_path.parent / "split-report.json"
report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(f"已保存：{report_path}")
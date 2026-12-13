"""Command-line entry point for maze data synthesis.

Usage examples
--------
# Small sample (used by the 03 integration): 8 boards per size = 144 QA items, 24 images
python gen.py --output ../../my-data/maze-sample --sample

# Full training set: 300 boards per size (900 boards / 5400 QA items)
python gen.py --output ../../my-data/maze-train --small 300 --medium 300 --large 300

# Re-running with another seed gives completely different boards; the same seed is byte-for-byte reproducible
python gen.py --output /tmp/maze-check --sample --seed 20251210
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mazegen import SIZES, generate_dataset, load_exclusions  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_EXCLUDE = os.path.normpath(
    os.path.join(HERE, "..", "..", "test_data", "excluded-states.txt")
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="生成 Maze 训练/验证数据（Java 版的 Python 复刻）")
    ap.add_argument("--output", required=True, help="输出目录（images/ states/ data.json 写在这里）")
    ap.add_argument("--small", type=int, default=0, help="9x9 棋盘数量")
    ap.add_argument("--medium", type=int, default=0, help="11x11 棋盘数量")
    ap.add_argument("--large", type=int, default=0, help="13x13 棋盘数量")
    ap.add_argument("--sample", action="store_true", help="等价于 --small 8 --medium 8 --large 8")
    ap.add_argument("--seed", type=int, default=20251210, help="随机种子（决定全部棋盘与选项顺序）")
    ap.add_argument("--start-id", type=int, default=0, help="image_id 起始值，默认 0")
    ap.add_argument("--exclude", default=DEFAULT_EXCLUDE, help="官方测试集状态指纹列表")
    ap.add_argument("--force", action="store_true", help="输出目录已有 data.json 时覆盖")
    ap.add_argument("--text-grid", action="store_true",
                    help="额外写出 data_textgrid.json：同一批题目的文本网格版（H2 配对训练用）")
    args = ap.parse_args(argv)

    if args.sample:
        counts = {9: 8, 11: 8, 13: 8}
    else:
        counts = {9: args.small, 11: args.medium, 13: args.large}
    if sum(counts.values()) == 0:
        ap.error("至少要给 --small/--medium/--large 之一，或用 --sample")

    out = os.path.abspath(args.output)
    data_json = os.path.join(out, "data.json")
    if os.path.exists(data_json) and not args.force:
        ap.error(f"{data_json} 已存在；换目录或加 --force（避免与上次生成混在一起）")

    exclusions = load_exclusions(args.exclude)
    print(f"排除指纹: {len(exclusions)} 条  <- {args.exclude}")
    print(f"输出目录: {out}")
    print(f"种子: {args.seed}  棋盘数: {counts}")

    stats = generate_dataset(out, counts, args.seed, exclusions,
                             start_id=args.start_id, text_grid=args.text_grid)

    print("\n完成:")
    for _label, size in SIZES:
        s = stats.per_size[size]
        print(f"  {size}x{size}: {s['made']} 个棋盘"
              f"（被测试集排除 {s['excluded']} 次，内部重复 {s['duplicate']} 次）")
    print(f"  总计 {stats.boards} 棋盘 / {stats.items} 条问答 / 随机尝试 {stats.trials} 次")
    print(f"  data.json: {data_json}")
    if args.text_grid:
        print(f"  data_textgrid.json: 同批题目的文本网格版（{stats.items} 条）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

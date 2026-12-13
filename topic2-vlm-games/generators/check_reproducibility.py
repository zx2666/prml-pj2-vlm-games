import argparse
import hashlib
import json
from pathlib import Path


# 计算文件的SHA-256哈希值
def calculate_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# 获取需要比较的文件
def get_hashes(folder):
    result = {}

    filenames = {
        "data.json",
        "train.json",
        "val.json",
        "meta.json",
        "split-report.json",
        "failed_questions.json",
        "generation-report.json"
    }

    for path in folder.rglob("*"):
        if not path.is_file():
            continue

        relative = path.relative_to(folder)

        if relative.parts[0] in ("images", "states") or \
                relative.as_posix() in filenames:

            result[relative.as_posix()] = calculate_hash(path)

    return result


# 命令行参数
parser = argparse.ArgumentParser(
    description="检查两次生成的Sokoban数据是否逐字节一致"
)

parser.add_argument("original", type=Path)
parser.add_argument("reproduced", type=Path)

args = parser.parse_args()

if not args.original.is_dir() or not args.reproduced.is_dir():
    parser.error("数据目录不存在")

if args.original.resolve() == args.reproduced.resolve():
    parser.error("请指定两个不同的数据目录")

first = get_hashes(args.original)
second = get_hashes(args.reproduced)

files = set(first) | set(second)

if not files:
    parser.error("未找到可比较的数据文件")

diff = sorted(
    path for path in files
    if first.get(path) != second.get(path)
)

report = {
    "original_files": len(first),
    "reproduced_files": len(second),
    "different_files": len(diff),
    "identical": len(diff) == 0,
    "differences": diff
}

print(json.dumps(report, ensure_ascii=False, indent=2))

report_path = args.original / "reproducibility-report.json"

report_path.write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print(f"验证报告已保存：{report_path}")

raise SystemExit(1 if diff else 0)
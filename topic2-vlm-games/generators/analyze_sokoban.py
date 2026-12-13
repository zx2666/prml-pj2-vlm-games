import json
from pathlib import Path
from collections import Counter, defaultdict

from state_guard import state_key


# 数据集目录
data_dir = Path("my-data/sokoban-v1")

# 读取数据
rows = json.loads(
    (data_dir / "data.json").read_text(encoding="utf-8")
)

# 保存统计结果
statistics = []


def log(message):
    print(message)
    statistics.append(message)


# 按棋盘文件和完整棋盘状态统计
board_questions = defaultdict(list)
unique_states = set()

for row in rows:
    board_questions[row["state"]].append(row["question_id"])

    state_path = data_dir / row["state"]
    state = json.loads(state_path.read_text(encoding="utf-8"))

    unique_states.add(state_key(row["game_name"], state))


# 1. 基本信息
log("===== 基本信息 =====")
log(f"题目总数：{len(rows)}")
log(f"棋盘文件数：{len(board_questions)}")
log(f"不同棋盘状态数：{len(unique_states)}")
log(f"重复棋盘数：{len(board_questions) - len(unique_states)}")


# 2. 每个棋盘的题目数量
log("\n===== 每盘题数分布 =====")

board_counts = Counter(
    len(questions) for questions in board_questions.values()
)

for count, number in sorted(board_counts.items()):
    log(f"{count} 道题：{number} 个棋盘")


# 3. 题型组合分布
log("\n===== 题型组合分布 =====")

combinations = Counter(
    tuple(sorted(questions))
    for questions in board_questions.values()
)

for combination, number in sorted(combinations.items()):
    log(f"{combination}：{number} 个棋盘")


# 4. 题型与难度的联合分布
log("\n===== 题型与难度分布 =====")

distribution = Counter(
    (row["qa_type"], row["qa_level"])
    for row in rows
)

for (qa_type, level), count in sorted(distribution.items()):
    percentage = count / len(rows) * 100
    log(f"{qa_type} | {level}：{count} ({percentage:.2f}%)")


# 5. 各题号数量
log("\n===== 各题号分布 =====")

question_counts = Counter(
    row["question_id"] for row in rows
)

for question_id, count in sorted(question_counts.items()):
    percentage = count / len(rows) * 100
    log(f"Q{question_id}：{count} ({percentage:.2f}%)")


# 6. 棋盘难度分布（按题目统计）
log("\n===== 棋盘难度分布 =====")

plot_counts = Counter(
    row["plot_level"] for row in rows
)

for level, count in sorted(plot_counts.items()):
    percentage = count / len(rows) * 100
    log(f"{level}：{count} ({percentage:.2f}%)")


# 7. 检查选项字段
log("\n===== 选项字段检查 =====")

missing_options = sum(
    "options" not in row for row in rows
)

empty_options = sum(
    not row.get("options") for row in rows
)

log(f"缺少 options 字段：{missing_options}")
log(f"缺少或为空的 options：{empty_options}")


# 8. 检查答案字段
log("\n===== 答案字段检查 =====")

missing_answers = sum(
    row.get("answer") is None or row.get("answer") == ""
    for row in rows
)

invalid_answers = sum(
    type(row.get("answer")) is not int
    or not 1 <= row["answer"] <= len(row.get("options") or [])
    for row in rows
)

log(f"缺少答案：{missing_answers}")
log(f"答案编号无效：{invalid_answers}")


# 9. 检查图片和状态文件
log("\n===== 文件完整性检查 =====")

missing_images = sum(
    not (data_dir / row["image"]).is_file()
    for row in rows
)

missing_states = sum(
    not (data_dir / row["state"]).is_file()
    for row in rows
)

log(f"图片缺失的题目数：{missing_images}")
log(f"状态文件缺失的题目数：{missing_states}")


# 10. 生成失败原因
log("\n===== 生成失败原因 =====")

failed_path = data_dir / "failed_questions.json"

if failed_path.exists():
    failed = json.loads(
        failed_path.read_text(encoding="utf-8")
    )

    reasons = Counter(
        item["reason"] for item in failed
    )

    log(f"生成失败题目总数：{len(failed)}")

    for reason, count in reasons.items():
        log(f"{reason}：{count}")

    success_rate = len(rows) / (len(rows) + len(failed)) * 100
    log(f"题目生成成功率：{success_rate:.2f}%")

else:
    log("未发现生成失败记录")


# 11. 提取三个真实样例
samples = []

for question_id in [1, 4, 6]:
    sample = next(
        (
            row for row in rows
            if row["question_id"] == question_id
        ),
        None
    )

    if sample:
        samples.append(sample)


# 如果存在缺少选项的题目，优先加入样例
missing_sample = next(
    (row for row in rows if not row.get("options")),
    None
)

if missing_sample:
    samples = [missing_sample] + [
        row for row in samples
        if row["data_id"] != missing_sample["data_id"]
    ][:2]


# 保存真实样例
sample_path = data_dir / "samples.json"

sample_path.write_text(
    json.dumps(samples, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

log(f"\n真实样例已保存：{sample_path}")


# 12. 保存统计报告
statistics_path = data_dir / "statistics.txt"

statistics_path.write_text(
    "\n".join(statistics) + "\n",
    encoding="utf-8"
)

print(f"统计报告已保存：{statistics_path}")
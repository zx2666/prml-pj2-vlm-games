import json
import re
from pathlib import Path
from collections import Counter, deque


# ==============================
# 1. 数据读取
# ==============================

data_dir = Path("my-data/sokoban-v1")

rows = json.loads(
    (data_dir / "data.json").read_text(encoding="utf-8")
)

DIRECTIONS = {
    "up": (-1, 0),
    "down": (1, 0),
    "left": (0, -1),
    "right": (0, 1)
}


# ==============================
# 2. 基础工具函数
# ==============================

# 根据方向计算下一位置
def move(position, direction):
    r, c = position
    dr, dc = DIRECTIONS[direction]

    return r + dr, c + dc


# 提取移动指令
def parse_moves(text):
    return re.findall(
        r"\b(up|down|left|right)\b",
        text.lower()
    )


# 提取坐标
def parse_positions(text):
    matches = re.findall(
        r"\((\d+),\s*(\d+)\)",
        text
    )

    return [
        (int(r), int(c))
        for r, c in matches
    ]


# 提取Q1和Q2中的移动序列
def extract_moves(question, qid):
    if qid == 1:
        pattern = r"makes these moves:\s*(.*?),\s*where"

    elif qid == 2:
        pattern = r"After the moves\s+(.*?),\s*where"

    else:
        raise ValueError("不支持的移动题型")

    match = re.search(
        pattern,
        question,
        re.IGNORECASE | re.DOTALL
    )

    if match is None:
        raise ValueError("无法提取移动序列")

    moves = parse_moves(match.group(1))

    if not moves:
        raise ValueError("移动序列为空")

    return moves


# ==============================
# 3. 棋盘解析
# ==============================

def parse_board(grid):
    floor = set()
    boxes = set()
    targets = set()
    player = None

    for r, line in enumerate(grid):
        for c, value in enumerate(line):

            # 非墙壁区域
            if value != 1:
                floor.add((r, c))

            # 箱子或目标上的箱子
            if value in (2, 4):
                boxes.add((r, c))

            # 目标位置
            if value in (3, 4, 6):
                targets.add((r, c))

            # 玩家位置
            if value in (5, 6):
                player = (r, c)

    if player is None:
        raise ValueError("未找到玩家")

    return player, frozenset(boxes), targets, floor


# ==============================
# 4. 玩家移动模拟
# ==============================

def player_move(player, boxes, direction, floor):

    next_pos = move(player, direction)

    # 玩家撞墙
    if next_pos not in floor:
        return player, boxes

    # 玩家尝试推动箱子
    if next_pos in boxes:

        box_next = move(next_pos, direction)

        # 箱子前方存在墙壁或其他箱子
        if box_next not in floor or box_next in boxes:
            return player, boxes

        # 更新箱子位置
        boxes = (boxes - {next_pos}) | {box_next}

    return next_pos, boxes


# ==============================
# 5. Q3：推箱子最少移动步数
# ==============================

def shortest_solution(player, boxes, targets, floor):

    queue = deque([(player, boxes, 0)])

    visited = {(player, boxes)}

    while queue:

        position, current_boxes, steps = queue.popleft()

        # 所有箱子均到达目标
        if current_boxes == targets:
            return steps

        for direction in DIRECTIONS:

            new_pos, new_boxes = player_move(
                position,
                current_boxes,
                direction,
                floor
            )

            state = (new_pos, new_boxes)

            if state not in visited:

                visited.add(state)

                queue.append(
                    (new_pos, new_boxes, steps + 1)
                )

    return None


# ==============================
# 6. Q6：最短路径搜索
# ==============================

def shortest_path(start, end, walkable):

    queue = deque([(start, 0)])

    visited = {start}

    while queue:

        position, distance = queue.popleft()

        if position == end:
            return distance

        for direction in DIRECTIONS:

            next_pos = move(position, direction)

            if next_pos in walkable and next_pos not in visited:

                visited.add(next_pos)

                queue.append(
                    (next_pos, distance + 1)
                )

    return None


# ==============================
# 7. 独立验证各类题目
# ==============================

def verify_question(row, grid):

    player, boxes, targets, floor = parse_board(grid)

    qid = row["question_id"]

    question = row["question"].split("Options:")[0]

    answer_id = row["answer"]

    options = row["options"]

    # 检查答案编号
    if type(answer_id) is not int:
        raise ValueError("答案编号类型错误")

    if not 1 <= answer_id <= len(options):
        raise ValueError("答案编号超出范围")

    answer = str(options[answer_id - 1]).strip()

    # --------------------------
    # Q1：玩家移动后的最终位置
    # --------------------------

    if qid == 1:

        moves = extract_moves(question, qid)

        for direction in moves:

            player, boxes = player_move(
                player,
                boxes,
                direction,
                floor
            )

        actual = parse_positions(answer)[0]

        return actual == player, str(player)

    # --------------------------
    # Q2：箱子独立移动后的最终位置
    # --------------------------

    if qid == 2:

        positions = parse_positions(question)

        if not positions:
            raise ValueError("无法提取箱子初始位置")

        box = positions[-1]

        if box not in boxes:
            raise ValueError("初始箱子位置错误")

        moves = extract_moves(question, qid)

        # 根据题目规则，玩家所在位置视为空地
        for direction in moves:

            next_pos = move(box, direction)

            if next_pos in floor:
                box = next_pos

        actual = parse_positions(answer)[0]

        return actual == box, str(box)

    # --------------------------
    # Q3：最少移动步数
    # --------------------------

    if qid == 3:

        steps = shortest_solution(
            player,
            boxes,
            targets,
            floor
        )

        if steps is None:
            return False, "棋盘无解"

        return int(answer) == steps, str(steps)

    # --------------------------
    # Q4：玩家当前位置
    # --------------------------

    if qid == 4:

        actual = parse_positions(answer)[0]

        return actual == player, str(player)

    # --------------------------
    # Q5：曼哈顿距离
    # --------------------------

    if qid == 5:

        if len(boxes) != 1 or len(targets) != 1:
            raise ValueError("Q5需要一个箱子和一个目标")

        box = next(iter(boxes))

        target = next(iter(targets))

        distance = (
            abs(box[0] - target[0])
            + abs(box[1] - target[1])
        )

        return int(answer) == distance, str(distance)

    # --------------------------
    # Q6：路径合法性与最短性
    # --------------------------

    if qid == 6:

        positions = parse_positions(question)

        if len(positions) < 2:
            raise ValueError("无法提取路径起点和终点")

        start, end = positions[-2:]

        # 将箱子视为墙壁
        walkable = floor - boxes

        if start != player:
            raise ValueError("路径起点与玩家位置不一致")

        position = start

        moves = parse_moves(answer)

        if not moves:
            raise ValueError("路径为空")

        # 检查每一步是否合法
        for direction in moves:

            position = move(position, direction)

            if position not in walkable:
                return False, "路径经过墙壁或箱子"

        # 检查是否到达目标位置
        if position != end:
            return False, f"未到达目标位置，目标为{end}"

        # 使用BFS重新计算最短距离
        shortest = shortest_path(
            start,
            end,
            walkable
        )

        if shortest is None:
            return False, "目标不可达"

        valid = len(moves) == shortest

        return valid, f"终点={end}, 最短步数={shortest}"

    raise ValueError(f"未知题型：{qid}")


# ==============================
# 8. 执行全部数据验证
# ==============================

total = Counter()
passed = Counter()
errors = []

for index, row in enumerate(rows, start=1):

    qid = row["question_id"]

    total[qid] += 1

    try:

        state_path = data_dir / row["state"]

        state = json.loads(
            state_path.read_text(encoding="utf-8")
        )

        valid, expected = verify_question(
            row,
            state["grid"]
        )

        if valid:

            passed[qid] += 1

        else:

            errors.append({
                "data_id": row["data_id"],
                "question_id": qid,
                "question": row["question"],
                "answer_id": row["answer"],
                "answer_content": row["options"][row["answer"] - 1],
                "expected": expected,
                "state": row["state"]
            })

    except Exception as error:

        errors.append({
            "data_id": row["data_id"],
            "question_id": qid,
            "error": str(error),
            "state": row["state"]
        })

    # 每500道题输出一次进度
    if index % 500 == 0:

        print(f"验证进度：{index}/{len(rows)}")


# ==============================
# 9. 输出验证结果
# ==============================

print("\n===== 答案验证结果 =====")

for qid in sorted(total):

    rate = passed[qid] / total[qid] * 100

    print(
        f"Q{qid}：{passed[qid]}/{total[qid]} "
        f"({rate:.2f}%)"
    )


print("\n===== 总体验证结果 =====")

print(f"总题目数：{len(rows)}")

print(f"验证通过：{sum(passed.values())}")

print(f"验证失败或异常：{len(errors)}")

accuracy = sum(passed.values()) / len(rows) * 100

print(f"验证通过率：{accuracy:.2f}%")


# ==============================
# 10. 保存验证报告
# ==============================

report = {
    "total": len(rows),
    "passed": sum(passed.values()),
    "failed": len(errors),
    "pass_rate": accuracy,
    "by_question": {
        str(qid): {
            "total": total[qid],
            "passed": passed[qid],
            "failed": total[qid] - passed[qid]
        }
        for qid in sorted(total)
    },
    "errors": errors
}

report_path = data_dir / "verification-report.json"

report_path.write_text(
    json.dumps(
        report,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

print(f"验证报告已保存：{report_path}")


# 输出前5条错误信息
if errors:

    print("\n===== 前5条错误记录 =====")

    for error in errors[:5]:

        print(
            json.dumps(
                error,
                ensure_ascii=False,
                indent=2
            )
        )
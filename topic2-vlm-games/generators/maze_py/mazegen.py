"""Maze 数据合成的 Python 复刻版（对应 topic2-vlm-games/generators/maze 的 Java 实现）。

改写动机
--------
1. 原版用 `new Random()` 不设种子，无法复现、无法做"数据量--效果"的对照实验；
2. 原版依赖 JDK17 + Gradle，本机没有 Java 环境，也不好在小样本上快速迭代；
3. 课程要求：允许换语言改写，但**必须保留完整状态排重逻辑**（见 state_key，
   与 generators/state_guard.py 逐字节一致）。

与原版的差异（均为有意为之，且不改变题目语义）
--------------------------------------------
* 所有随机数来自显式种子：同一 (seed, size, index) 必然生成同一棋盘；
* 选项顺序：原版依赖 HashSet 的遍历顺序（JVM 相关、跨机不稳定），这里在保持
  "正确答案位置随机" 的前提下改成确定性构造（去重后按种子洗牌）；
  qa5 仍按原版"按选项长度升序"排列，以维持与官方测试集一致的分布；
* 排重除官方测试集外，还排掉本次生成内部重复的棋盘（原版没有查自身重复）；
* 图片渲染用 Pillow 复刻 Java2D 的几何（见 render_board），像素级误差见 verify_official.py。
"""

from __future__ import annotations

import hashlib
import json
import os
import random
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFont

# --------------------------------------------------------------------------- #
# 常量（与 com.zjt.constants 一致）
# --------------------------------------------------------------------------- #
EMPTY, WALL, PLAYER, GOAL = 0, 1, 2, 3
CELL_SIZE = 30
PAD = 50  # imageWidth - mazeWidth = 100 -> 左右各 50

SIZES = [("Small", 9), ("Medium", 11), ("Large", 13)]
PLOT_LEVEL = {9: "Easy", 11: "Medium", 13: "Hard"}

RULES_PREFIX = (
    "**Rules:**\n"
    "1. This is a maze mini-game.The player needs to navigate around obstacles to reach the destination and achieve victory.\n"
    "2. The red circle represents the player, the green block is the goal and the blue blocks are obstacles.\n"
    "3. The player can only move within the white blocks.\n"
    "4. The coordinates are given in the format (row, col), where row represents the vertical position and col represents the horizontal position.\n\n"
    "**Question:** "
)

# 文本网格版（H2：图像 ↔ 文本网格配对）的规则前缀。答案与图像版完全相同，
# 只把"看图"换成"读字符网格"，用来把"看图→符号化"这一步显式变成训练目标。
TEXT_RULES_PREFIX = (
    "**Rules:**\n"
    "1. This is a maze mini-game.The player needs to navigate around obstacles to reach the destination and achieve victory.\n"
    "2. The maze is given below as a text grid, one character per cell.\n"
    "3. '#' is a wall (obstacle), '.' is an empty cell, 'P' is the player, 'G' is the goal.\n"
    "4. The player can only move onto '.' cells.\n"
    "5. The coordinates are given in the format (row, col); rows and columns are indexed from 0, and the top-left cell is (0, 0).\n\n"
)

# com.zjt.templates.templates.AvailableDirections 里的四组候选
_OPTS1 = ["up", "down", "left", "right"]
_OPTS2 = ["up, down", "up, left", "up, right", "down, left", "down, right", "left, right"]
_OPTS3 = ["up, down, left", "up, down, right", "up, left, right", "down, left, right"]
_OPTS4 = ["up, down, left, right"]

WALL_RGB = (173, 216, 230)
# java.awt.Color.LIGHT_GRAY 是 (192,192,192)，不是 CSS 的 211；实测官方图像里网格线就是 192。
GRID_RGB = (192, 192, 192)


# --------------------------------------------------------------------------- #
# 状态指纹：必须与 generators/state_guard.py 完全一致
# --------------------------------------------------------------------------- #
def state_key(grid: list[list[int]], game: str = "maze") -> str:
    """game:rows:cols:r0c0,r0c1,...;r1c0,...  的 SHA-256（小写 hex）。

    只在生成端做一次即可；这里刻意不复用 state_guard（它按需 import），
    以免生成器在裁剪过的环境里跑不起来。
    """
    n_row, n_col = len(grid), len(grid[0])
    body = ";".join(",".join(str(v) for v in row) for row in grid)
    raw = f"{game}:{n_row}:{n_col}:{body}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_exclusions(path: str) -> set[str]:
    ex: set[str] = set()
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            k = line.strip()
            if not k:
                continue
            if len(k) != 64 or any(c not in "0123456789abcdef" for c in k):
                raise ValueError(f"非法排除项（应为 64 位小写 hex）: {k!r}（来自 {path}）")
            ex.add(k)
    if not ex:
        raise ValueError(f"排除列表为空: {path}")
    return ex


# --------------------------------------------------------------------------- #
# 棋盘生成（MazeGen.generateMaze 的等价实现）
# --------------------------------------------------------------------------- #
@dataclass
class Board:
    grid: list[list[int]]
    player: tuple[int, int]
    goal: tuple[int, int]

    @property
    def rows(self) -> int:
        return len(self.grid)

    @property
    def cols(self) -> int:
        return len(self.grid[0])

    def state_dict(self) -> dict:
        return {
            "maze": [list(row) for row in self.grid],
            "size": [self.rows, self.cols],
            "playerPosition": list(self.player),
            "endPosition": list(self.goal),
        }


def _carve(grid: list[list[int]], row: int, col: int, rng: random.Random) -> None:
    dirs = [(-2, 0), (0, 2), (2, 0), (0, -2)]
    rng.shuffle(dirs)
    for dr, dc in dirs:
        nr, nc = row + dr, col + dc
        if 0 < nr < len(grid) - 1 and 0 < nc < len(grid[0]) - 1 and grid[nr][nc] == WALL:
            grid[row + dr // 2][col + dc // 2] = EMPTY
            grid[nr][nc] = EMPTY
            _carve(grid, nr, nc, rng)


def generate_board(rows: int, cols: int, rng: random.Random) -> Board:
    """随机 DFS 生成完美迷宫，再按原版规则放置玩家与终点。"""
    if rows % 2 == 0 or cols % 2 == 0:
        raise ValueError("迷宫行列数必须为奇数")
    grid = [[WALL] * cols for _ in range(rows)]
    grid[1][1] = EMPTY
    _carve(grid, 1, 1, rng)

    # ---- placePlayerAndGoal ----
    empty = [(r, c) for r in range(rows) for c in range(cols) if grid[r][c] == EMPTY]
    if not empty:
        raise RuntimeError("没有空格可放玩家")
    player = rng.choice(empty)

    cells = [(r, c) for (r, c) in empty if (r, c) != player]
    dists = [abs(r - player[0]) + abs(c - player[1]) for (r, c) in cells]
    uniq = sorted(set(dists), reverse=True)
    target = uniq[2] if len(uniq) >= 3 else (uniq[1] if len(uniq) >= 2 else uniq[0])
    goal = rng.choice([cell for cell, d in zip(cells, dists) if d == target])

    grid[player[0]][player[1]] = PLAYER
    grid[goal[0]][goal[1]] = GOAL
    return Board(grid=grid, player=player, goal=goal)


# --------------------------------------------------------------------------- #
# 求解：随机 DFS + 转向计数（MazeUtils 的等价实现）
# --------------------------------------------------------------------------- #
_DIRS = [(-1, 0, "up"), (1, 0, "down"), (0, -1, "left"), (0, 1, "right")]


def get_direction(a: tuple[int, int], b: tuple[int, int]) -> str:
    dr, dc = b[0] - a[0], b[1] - a[1]
    return {(-1, 0): "up", (1, 0): "down", (0, -1): "left", (0, 1): "right"}.get((dr, dc), "invalid")


def _walkable(grid: list[list[int]], r: int, c: int) -> bool:
    return 0 <= r < len(grid) and 0 <= c < len(grid[0]) and grid[r][c] in (EMPTY, GOAL)


def dfs_solve(board: Board, rng: random.Random) -> tuple[list[tuple[int, int]], str]:
    """随机 DFS 找到第一条到终点的路径，同时产出与 Java 版同格式的过程描述。

    返回 (path, info)。path 是一串相邻格坐标，从玩家位置到终点。
    """
    grid = [row[:] for row in board.grid]
    goal = board.goal
    visited = [[False] * board.cols for _ in range(board.rows)]

    path: list[tuple[int, int]] = [board.player]
    visited[board.player[0]][board.player[1]] = True

    # 栈元素：(格子, 已考察到第几个方向)
    stack: list[list] = [[board.player, 0]]
    dirs = [d for d in _DIRS]
    rng.shuffle(dirs)
    shuffled: dict[tuple[int, int], list[tuple[int, int, str]]] = {board.player: dirs}

    info: list[str] = ["Let\u2019s figure out the path to the goal step by step.\n"]
    step = 1
    while stack:
        cur, idx = stack[-1]
        nbrs = shuffled.get(cur)
        if nbrs is None:
            nbrs = rng.sample(_DIRS, len(_DIRS))
            shuffled[cur] = nbrs
        if idx < len(nbrs):
            dr, dc, _name = nbrs[idx]
            stack[-1][1] += 1
            nr, nc = cur[0] + dr, cur[1] + dc
            if not _walkable(grid, nr, nc) or visited[nr][nc]:
                continue
            visited[nr][nc] = True
            path.append((nr, nc))
            stack.append([(nr, nc), 0])
            info.append(f"Step {step}. ")
            step += 1
            info.append(
                f"Go {get_direction(cur, (nr, nc))}, from ({cur[0]}, {cur[1]}) to ({nr}, {nc}). "
            )
            if (nr, nc) == goal:
                info.append("Achieved the goal!")
                return path, "".join(info)
            continue

        # 回溯
        stack.pop()
        if stack:
            back = stack[-1][0]
            if path[-1] != back:
                info.append(
                    f"Oops! We hit a dead end. Going back to the last unexplored branch at ({back[0]}, {back[1]})."
                )
                while path and path[-1] != back:
                    path.pop()
        info.append("\n")

    return path, "".join(info)


def path_to_string(path: list[tuple[int, int]]) -> str:
    return ", ".join(f"({r}, {c})" for r, c in path)


def path_actions(path: list[tuple[int, int]]) -> list[str]:
    return [get_direction(path[i - 1], path[i]) for i in range(1, len(path))]


def count_turns(path: list[tuple[int, int]]) -> tuple[int, str]:
    """返回 (转弯次数, 过程描述)；口径与 MazeUtils.countTurns 相同。"""
    if path is None or len(path) < 2:
        return 0, ""
    info = ["Let's count the number of turns step by step.\n"]
    turns = 0
    prev = get_direction(path[0], path[1])
    for i in range(2, len(path)):
        cur = get_direction(path[i - 1], path[i])
        info.append(f"Step {i}. ")
        if cur != prev:
            info.append(f"Turn detected: from {prev} to {cur}.\n")
            turns += 1
            prev = cur
        else:
            info.append("No turn detected.\n")
    return turns, "".join(info)


def available_directions(board: Board) -> list[str]:
    out = []
    for dr, dc, name in _DIRS:
        if _walkable(board.grid, board.player[0] + dr, board.player[1] + dc):
            out.append(name)
    return out


# --------------------------------------------------------------------------- #
# 六种题型（templates/ 的等价实现）
# --------------------------------------------------------------------------- #
def _coord(r: int, c: int) -> str:
    return f"({r}, {c})"


def _finish(question: str, options: list[str], answer_text: str, question_id: int) -> tuple[str, list[str] | None, str]:
    """按 A/B/C… 编号选项并回填答案字母。"""
    if not options:
        return question, None, ""
    letters = "ABCDEFGH"
    labeled, answer = [], ""
    for i, opt in enumerate(options):
        labeled.append(f"{letters[i]}. {opt}")
        if opt == answer_text:
            answer = letters[i]
    if not answer:
        raise RuntimeError(f"qa{question_id}: 正确答案不在选项里")
    return question + "".join("\n" + o for o in labeled), labeled, answer


def _base(data_id: str, question_id: int, qa_type: str, qa_level: str,
          desc: str, image: str, state: str, plot_level: str) -> dict:
    return {
        "game_name": "maze",
        "data_id": data_id,
        "qa_type": qa_type,
        "question_id": question_id,
        "question_description": desc,
        "image": image,
        "state": state,
        "plot_level": plot_level,
        "qa_level": qa_level,
    }


def build_qa(board: Board, image_id: int, rng: random.Random,
             qa6_direction: str | None = None) -> list[dict]:
    """生成一个棋盘对应的 6 道题（顺序与原版注册顺序一致）。"""
    image = f"images/image_{image_id:05d}.png"
    state = f"states/state_{image_id:05d}.json"
    plot_level = PLOT_LEVEL[board.rows]
    pr, pc = board.player
    gr, gc = board.goal
    items: list[dict] = []

    def did(qid: int) -> str:
        return f"maze_{image_id:05d}_{qid:02d}"

    # ---- qa1 PlayerPosition ----
    ans_str = _coord(pr, pc)
    raw = [ans_str, _coord(pr + 1, pc), _coord(pr - 1, pc), _coord(pr, pc + 1), _coord(pr, pc - 1)]
    opts = list(dict.fromkeys(raw))
    rng.shuffle(opts)
    q = RULES_PREFIX + "Which of the following are the coordinates of the player?\n\n**Options:**"
    q, labeled, answer = _finish(q, opts, ans_str, 1)
    items.append({
        **_base(did(1), 1, "Target Perception", "Easy", "Ask for the position of player.",
                image, state, plot_level),
        "question": q,
        "answer": answer,
        "options": labeled,
        "analysis": "Take a look at the game screen, the red circle represents the player.\n"
                    f"The coordinates of player are {ans_str}, so the right option is {answer}",
    })

    # ---- qa2 GoalPosition（保留原版笔误：问号后多一个引号、Optoins）----
    ans_str = _coord(gr, gc)
    raw = [ans_str, _coord(gr + 1, gc), _coord(gr - 1, gc), _coord(gr, gc + 1), _coord(gr, gc - 1)]
    opts = list(dict.fromkeys(raw))
    rng.shuffle(opts)
    q = RULES_PREFIX + 'Which of the following are the coordinates of the goal?"\n\n**Optoins:**'
    q, labeled, answer = _finish(q, opts, ans_str, 2)
    items.append({
        **_base(did(2), 2, "Target Perception", "Easy", "Ask for the position of goal within the maze.",
                image, state, plot_level),
        "question": q,
        "answer": answer,
        "options": labeled,
        "analysis": "Take a look at the game screen, the green block represents the goal.\n"
                    f"The coordinates of goal are {ans_str}, so the right option is {answer}",
    })

    # ---- qa6 PositionAfterMoving ----
    direction = qa6_direction or rng.choice(available_directions(board))
    delta = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}[direction]
    ans_str = _coord(pr + delta[0], pc + delta[1])
    raw = [ans_str, _coord(pr + 1, pc), _coord(pr - 1, pc), _coord(pr, pc + 1),
           _coord(pr, pc - 1), _coord(pr, pc)]
    opts = list(dict.fromkeys(raw))
    rng.shuffle(opts)
    q = (RULES_PREFIX + "What are the coordinates of player after moving "
         + direction + "?\n\n**Options:**")
    q, labeled, answer = _finish(q, opts, ans_str, 6)
    items.append({
        **_base(did(6), 6, "State Prediction", "Medium", "The position after moving.",
                image, state, plot_level),
        "question": q,
        "answer": answer,
        "options": labeled,
        "analysis": f"Observe the screen, the position of player is ({pr},{pc})"
                    f". After moving {direction}, the player is in {ans_str}"
                    f". Therefore, the right option is {answer}",
    })

    # ---- qa5 AvailableDirections ----
    avail = available_directions(board)
    ans_str = ", ".join(avail)
    opts = []
    for pool, cnt in ((_OPTS1, 2), (_OPTS2, 2), (_OPTS3, 2), (_OPTS4, 1)):
        opts.extend(rng.sample(pool, k=min(cnt, len(pool))))
    opts.append(ans_str)
    opts = sorted(dict.fromkeys(opts), key=lambda s: (len(s), s))

    q = RULES_PREFIX + "Which directions are available to move now?\n\n**Options:**"
    q, labeled, answer = _finish(q, opts, ans_str, 5)
    analysis = f"The player is on ({pr}, {pc})" + ", and"
    for d in avail:
        if d == "up":
            analysis += f" ({pr - 1}, {pc})"
        elif d == "down":
            analysis += f" ({pr + 1}, {pc})"
        elif d == "left":
            analysis += f" ({pr}, {pc - 1})"
        else:
            analysis += f" ({pr}, {pc + 1})"
    analysis += f" is empty. The player can move {ans_str}. Therefore, The option is {answer}"
    items.append({
        **_base(did(5), 5, "Target Perception", "Easy", "Ask for the available directions to move are currently.",
                image, state, plot_level),
        "question": q,
        "answer": answer,
        "options": labeled,
        "analysis": analysis,
    })

    # ---- qa3 FindPathToGoal ----
    path, info = dfs_solve(board, rng)
    actions = path_actions(path)
    if not actions or path[-1] != board.goal:
        raise RuntimeError(f"board {image_id}: 未找到通向终点的路径")

    def random_path(n: int) -> str:
        return ", ".join(rng.choice(["up", "down", "left", "right"]) for _ in range(n + 1))

    ans_str = ", ".join(actions)
    opts = [ans_str] + [random_path(len(actions)) for _ in range(4)]
    opts = list(dict.fromkeys(opts))
    rng.shuffle(opts)
    q = RULES_PREFIX + "Which sequence of movements will allow the player to reach the destination?\n\n**Options:**"
    q, labeled, answer = _finish(q, opts, ans_str, 3)
    items.append({
        **_base(did(3), 3, "State Prediction", "Medium", "Find the path to the goal",
                image, state, plot_level),
        "question": q,
        "answer": answer,
        "options": labeled,
        "analysis": info + "\n\nTherefore, the right sequence of movements are: " + ans_str
                    + "\nThe right option is " + answer,
    })

    # ---- qa4 TurnCount（无选项，答案为数字）----
    path2, info2 = dfs_solve(board, rng)
    turns, info_turn = count_turns(path2)
    q = RULES_PREFIX + ("Find the path to the finish and count the number of turns it takes to get there. "
                        "You only need to provide one number.")
    items.append({
        **_base(did(4), 4, "State Prediction", "Hard", "Count how many turns it takes to reach the finish.",
                image, state, plot_level),
        "question": q,
        "answer": str(turns),
        "analysis": "First," + info2 + "Therefore, the path is: " + path_to_string(path2)
                    + "\n\nThen," + info_turn + f"\nIn summary, the total number of turns is {turns}",
    })
    # Gson 默认不序列化 null 字段：官方数据里 qa4 行没有 options 键，这里保持一致
    return items


# --------------------------------------------------------------------------- #
# 渲染（ImageGen.drawMaze 的等价实现）
# --------------------------------------------------------------------------- #
_FONT_CACHE: dict[int, ImageFont.FreeTypeFont] = {}


def to_text_grid(board: Board) -> str:
    """把一个棋盘渲染成字符网格（P=玩家, G=终点, #=墙, .=空地）。"""
    pr, pc = board.player
    gr, gc = board.goal
    lines = []
    for r in range(board.rows):
        cells = []
        for c in range(board.cols):
            if (r, c) == (pr, pc):
                ch = "P"
            elif (r, c) == (gr, gc):
                ch = "G"
            elif board.grid[r][c] == WALL:
                ch = "#"
            else:
                ch = "."
            cells.append(ch)
        lines.append(f"row {r:>2}: " + " ".join(cells))
    head = "     col: " + " ".join(f"{c % 10}" for c in range(board.cols))
    return "**Grid:**\n```\n" + head + "\n" + "\n".join(lines) + "\n```\n"


def build_textgrid_qa(board: Board, items: list[dict]) -> list[dict]:
    """把图像版 6 道题改写成等价文本网格版（答案/选项/解析都不变）。"""
    grid = to_text_grid(board)
    out = []
    for item in items:
        q = item["question"]
        if not q.startswith(RULES_PREFIX):
            raise ValueError(f"{item['data_id']}: 题干不以 RULES_PREFIX 开头，无法改写")
        tail = q[len(RULES_PREFIX):]
        new = dict(item)
        new["question"] = TEXT_RULES_PREFIX + grid + "**Question:** " + tail
        new["input_modality"] = "text_grid"
        out.append(new)
    return out


def _font(size: int = 20) -> ImageFont.FreeTypeFont:
    if size not in _FONT_CACHE:
        for name in ("arial.ttf", "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
            try:
                _FONT_CACHE[size] = ImageFont.truetype(name, size)
                break
            except OSError:
                continue
        else:  # 没有 TrueType 时退回位图字体（尺寸会有偏差，仅作兜底）
            _FONT_CACHE[size] = ImageFont.load_default()
    return _FONT_CACHE[size]


def _disc(img: Image.Image, x: int, y: int, d: int, color: tuple[int, int, int], ss: int = 8) -> None:
    """抗锯齿圆：8 倍超采样后 LANCZOS 缩回，接近 Java2D fillOval 的边缘。"""
    tile = Image.new("RGBA", (d * ss, d * ss), (0, 0, 0, 0))
    ImageDraw.Draw(tile).ellipse([0, 0, d * ss - 1, d * ss - 1], fill=color + (255,))
    img.alpha_composite(tile.resize((d, d), Image.LANCZOS), (x, y))


def render_board(board: Board, path: list[tuple[int, int]] | None = None) -> Image.Image:
    """画一张与官方测试图同风格的棋盘图（RGBA）。"""
    rows, cols = board.rows, board.cols
    w, h = cols * CELL_SIZE + 100, rows * CELL_SIZE + 100
    left, top = (w - cols * CELL_SIZE) // 2, PAD

    img = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    draw = ImageDraw.Draw(img, "RGBA")
    font = _font(20)

    for i in range(rows):
        draw.text((left - 30, top + i * CELL_SIZE + CELL_SIZE // 2 + 5), str(i),
                  fill=(0, 0, 0, 255), font=font, anchor="ls")
    for j in range(cols):
        draw.text((left + j * CELL_SIZE + CELL_SIZE // 2 - 5, top - 10), str(j),
                  fill=(0, 0, 0, 255), font=font, anchor="ls")

    for r in range(rows):
        for c in range(cols):
            x, y = left + c * CELL_SIZE, top + r * CELL_SIZE
            v = board.grid[r][c]
            cell = (255, 255, 255)
            if v == WALL:
                cell = WALL_RGB
            elif v == PLAYER:
                cell = (255, 255, 255)
            elif v == GOAL:
                cell = (0, 255, 0)
            draw.rectangle([x, y, x + CELL_SIZE - 1, y + CELL_SIZE - 1], fill=cell + (255,))
            if v == PLAYER:
                d = CELL_SIZE // 2
                _disc(img, x + CELL_SIZE // 4, y + CELL_SIZE // 4, d, (255, 0, 0))

    # 网格线：Java 里每个格子的 drawRect 落在整像素上，最终效果是每个格子边界一条
    # 1px 实色线（后画的格子填充会盖掉再补回来），因此这里最后统一按整像素画一遍。
    for k in range(rows + 1):
        y = top + k * CELL_SIZE
        draw.line([(left, y), (left + cols * CELL_SIZE, y)], fill=GRID_RGB + (255,), width=1)
    for k in range(cols + 1):
        x = left + k * CELL_SIZE
        draw.line([(x, top), (x, top + rows * CELL_SIZE)], fill=GRID_RGB + (255,), width=1)

    if path:
        # 仅用于自检可视化，正式数据不出路径
        draw.line([(left + c * CELL_SIZE + CELL_SIZE // 2, top + r * CELL_SIZE + CELL_SIZE // 2)
                   for r, c in path], fill=(255, 165, 0, 255), width=3)
    return img


# --------------------------------------------------------------------------- #
# 数据合成
# --------------------------------------------------------------------------- #
@dataclass
class GenStats:
    boards: int = 0
    items: int = 0
    excluded_hits: int = 0
    dup_hits: int = 0
    trials: int = 0
    per_size: dict = field(default_factory=dict)


def board_rng(seed: int, size: int, index: int) -> random.Random:
    """(seed, size, index) -> 独立的确定性随机源。"""
    digest = hashlib.sha256(f"{seed}|{size}|{index}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def generate_dataset(out_dir: str, counts: dict[int, int], seed: int,
                     exclusions: set[str], start_id: int = 0,
                     max_trials: int = 20000, quiet: bool = False,
                     text_grid: bool = False) -> GenStats:
    """按 sizes 生成数据，写出 images/ states/ data.json（可选 data_textgrid.json）。

    counts: {9: n_small, 11: n_medium, 13: n_large}
    """
    os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "states"), exist_ok=True)

    stats = GenStats()
    seen: set[str] = set()
    data: list[dict] = []
    text_data: list[dict] = []
    image_id = start_id

    for size in (9, 11, 13):
        n = counts.get(size, 0)
        stats.per_size[size] = {"requested": n, "made": 0, "excluded": 0, "duplicate": 0}
        for idx in range(n):
            rng = board_rng(seed, size, idx)
            for _try in range(max_trials):
                stats.trials += 1
                board = generate_board(size, size, rng)
                key = state_key(board.grid)
                if key in exclusions:
                    stats.excluded_hits += 1
                    stats.per_size[size]["excluded"] += 1
                    continue
                if key in seen:
                    stats.dup_hits += 1
                    stats.per_size[size]["duplicate"] += 1
                    continue
                break
            else:
                raise RuntimeError(f"size={size} idx={idx}: 试了 {max_trials} 次仍被排除/重复")
            seen.add(key)

            items = build_qa(board, image_id, rng)
            render_board(board).save(os.path.join(out_dir, "images", f"image_{image_id:05d}.png"))
            with open(os.path.join(out_dir, "states", f"state_{image_id:05d}.json"), "w",
                      encoding="utf-8", newline="\n") as fh:
                json.dump(board.state_dict(), fh, indent=2, ensure_ascii=False)
                fh.write("\n")
            data.extend(items)
            if text_grid:
                text_data.extend(build_textgrid_qa(board, items))
            stats.boards += 1
            stats.items += len(items)
            stats.per_size[size]["made"] += 1
            if not quiet and (idx + 1) % 50 == 0:
                print(f"  [{size}x{size}] {idx + 1}/{n} 完成", flush=True)
            image_id += 1

    data_path = os.path.join(out_dir, "data.json")
    with open(data_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    with open(data_path, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()

    if text_grid:
        tg_path = os.path.join(out_dir, "data_textgrid.json")
        with open(tg_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(text_data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
    else:
        tg_path = None

    meta = {
        "generator": "generators/maze_py (python port of generators/maze)",
        "seed": seed,
        "counts": {str(k): v for k, v in counts.items()},
        "boards": stats.boards,
        "items": stats.items,
        "trials": stats.trials,
        "excluded_hits": stats.excluded_hits,
        "duplicate_hits": stats.dup_hits,
        "per_size": {str(k): v for k, v in stats.per_size.items()},
        "first_image_id": start_id,
        "data_json_sha256": digest,
        "text_grid_json": os.path.basename(tg_path) if tg_path else None,
        "num_exclusions_loaded": len(exclusions),
    }
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(meta, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return stats

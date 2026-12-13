"""Validate the Python replica against the official test set.

Four checks are performed (any failure exits with a non-zero code, so it works as a regression test):
1. Deterministic recomputation: the qa1/qa2/qa5/qa6 answers must be uniquely derivable from the state;
2. Path self-proof: the qa3 answer path must start at the player, every step must be legal, and the goal must be correct;
3. Turn-count self-proof: the qa4 analysis states the path; recomputing the turns must equal the answer;
4. Render alignment: redraw the board from the state and compare it pixel by pixel with the official image.

Usage:
    python verify_official.py [--limit 0] [--no-render] [--report PATH]
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mazegen import (  # noqa: E402
    Board, available_directions, build_qa, count_turns, render_board, state_key,
)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
TEST_JSON = os.path.join(REPO, "test_data", "games_data_test.json")
# The paths in the image / state fields are relative to test_data/
TEST_ROOT = os.path.join(REPO, "test_data")


def _opt_text(options: list[str], answer: str) -> str:
    """Extract the answer text from 'A. (0, 1)'."""
    for opt in options:
        label, _, text = opt.partition(". ")
        if label.strip() == answer.strip():
            return text
    raise AssertionError(f"答案 {answer!r} 不在选项里: {options}")


def _board_from_state(path: str) -> Board:
    with open(path, "r", encoding="utf-8") as fh:
        s = json.load(fh)
    grid = s["maze"]
    player = (s["playerPosition"][0], s["playerPosition"][1])
    goal = (s["endPosition"][0], s["endPosition"][1])
    assert (len(grid), len(grid[0])) == (s["size"][0], s["size"][1]), f"{path}: size 与 maze 不一致"
    return Board(grid=grid, player=player, goal=goal)


def _simulate(board: Board, actions: list[str]) -> list[tuple[int, int]]:
    delta = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
    cur = board.player
    path = [cur]
    for a in actions:
        if a not in delta:
            raise AssertionError(f"非法动作 {a!r}")
        nxt = (cur[0] + delta[a][0], cur[1] + delta[a][1])
        r, c = nxt
        if not (0 <= r < board.rows and 0 <= c < board.cols):
            raise AssertionError(f"走出边界: {cur} -> {nxt}")
        if board.grid[r][c] not in (0, 3):
            raise AssertionError(f"撞墙: {cur} -> {nxt} (grid={board.grid[r][c]})")
        cur = nxt
        path.append(cur)
    return path


_PATH_RE = re.compile(r"\((\d+), (\d+)\)")
_LETTER_RE = re.compile(r"(option is )([A-H])")
_Q6_DIR_RE = re.compile(r"moving (up|down|left|right)\?")


def _static_head(question: str) -> str:
    """The question with the option list removed (option order in the official data is HashSet order, hence not comparable)."""
    return question.split("\nA. ")[0]


def _norm_analysis(text: str) -> str:
    return _LETTER_RE.sub(r"\1X", text)


def _check_text(row: dict, ours: dict, board: Board) -> list[str]:
    """Compare the static text of question/description/analysis against the official data, verbatim."""
    problems = []
    qid = row["question_id"]
    if row["question_description"] != ours["question_description"]:
        problems.append(f"question_description 不一致: {row['question_description']!r}")
    if qid == 4:
        if row["question"] != ours["question"]:
            problems.append("qa4 题面不一致")
    else:
        a, b = _static_head(row["question"]), _static_head(ours["question"])
        if qid == 6:
            a = _Q6_DIR_RE.sub("moving X?", a)
            b = _Q6_DIR_RE.sub("moving X?", b)
        if a != b:
            problems.append(f"qa{qid} 题面静态部分不一致:\n  off={a[-70:]!r}\n  our={b[-70:]!r}")
    if qid in (1, 2, 6):
        set_off = {o.partition(". ")[2] for o in row["options"]}
        set_our = {o.partition(". ")[2] for o in ours["options"]}
        if set_off != set_our:
            problems.append(f"qa{qid} 选项集合不一致: off-only={set_off - set_our} our-only={set_our - set_off}")
    if qid in (1, 2, 5, 6):
        if _norm_analysis(row["analysis"]) != _norm_analysis(ours["analysis"]):
            problems.append(f"qa{qid} analysis 静态部分不一致")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只校验前 N 个棋盘（0 表示全部）")
    ap.add_argument("--no-render", action="store_true", help="跳过像素对比")
    ap.add_argument("--report", default=os.path.join(REPO, "my-data", "verify-report.json"))
    args = ap.parse_args(argv)

    with open(TEST_JSON, "r", encoding="utf-8") as fh:
        all_rows = json.load(fh)
    rows = [r for r in all_rows if r["game_name"] == "maze"]
    by_state: dict[str, list[dict]] = {}
    for r in rows:
        by_state.setdefault(r["state"], []).append(r)
    boards = sorted(by_state)
    if args.limit:
        boards = boards[: args.limit]

    fails: list[str] = []
    stats = {"boards": 0, "rows": 0, "qa1": 0, "qa2": 0, "qa5": 0, "qa6": 0, "qa3": 0,
             "qa4": 0, "render_checked": 0, "render_identical": 0, "text": {}}
    pix = {"max_mean_abs": 0.0, "max_frac_gt8": 0.0, "mean_abs": [], "frac_gt8": []}

    for state_rel in boards:
        board = _board_from_state(os.path.join(TEST_ROOT, state_rel))
        stats["boards"] += 1
        q6 = max((x for x in by_state[state_rel] if x["question_id"] == 6),
                 key=lambda x: x["data_id"])
        m6 = _Q6_DIR_RE.search(q6["question"])
        ours_by_qid = {item["question_id"]: item
                       for item in build_qa(board, 0, random.Random(0),
                                            qa6_direction=m6.group(1) if m6 else None)}
        for r in by_state[state_rel]:
            stats["rows"] += 1
            qid = r["question_id"]
            try:
                problems = _check_text(r, ours_by_qid[qid], board)
                if problems:
                    raise AssertionError("; ".join(problems))
                stats["text"][qid] = stats["text"].get(qid, 0) + 1
            except AssertionError as exc:
                fails.append(f"{r['data_id']} {r['state']} qa{qid} [text]: {exc}")
            try:
                if qid in (1, 2):
                    target = board.player if qid == 1 else board.goal
                    expected = f"({target[0]}, {target[1]})"
                    got = _opt_text(r["options"], r["answer"])
                    assert got == expected, f"题干答案 {got!r} != {expected!r}"
                    stats[f"qa{qid}"] += 1
                elif qid == 5:
                    expected = ", ".join(available_directions(board))
                    got = _opt_text(r["options"], r["answer"])
                    assert got == expected, f"可用方向 {got!r} != {expected!r}"
                    stats["qa5"] += 1
                elif qid == 6:
                    m = re.search(r"after moving (up|down|left|right)\?", r["question"])
                    assert m, "qa6 题面里找不到方向"
                    d = m.group(1)
                    delta = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}[d]
                    expected = f"({board.player[0] + delta[0]}, {board.player[1] + delta[1]})"
                    got = _opt_text(r["options"], r["answer"])
                    assert got == expected, f"移动后位置 {got!r} != {expected!r}"
                    stats["qa6"] += 1
                elif qid == 3:
                    text = _opt_text(r["options"], r["answer"])
                    path = _simulate(board, [a.strip() for a in text.split(",")])
                    assert path[-1] == board.goal, "qa3 答案路径没到终点"
                    assert len(set(path)) == len(path), "qa3 答案路径不是简单路径"
                    stats["qa3"] += 1
                elif qid == 4:
                    m = re.search(r"Therefore, the path is: (.*?)\n\nThen,", r["analysis"], re.S)
                    assert m, "qa4 analysis 里找不到路径"
                    coords = [(int(a), int(b)) for a, b in _PATH_RE.findall(m.group(1))]
                    assert coords[0] == board.player, "qa4 路径起点不是玩家"
                    assert coords[-1] == board.goal, "qa4 路径终点不是目标"
                    for a, b in zip(coords, coords[1:]):
                        assert abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1, f"qa4 路径不连续 {a}->{b}"
                    turns, _ = count_turns(coords)
                    assert str(turns) == str(r["answer"]).strip(), f"转弯数 {turns} != answer {r['answer']}"
                    stats["qa4"] += 1
            except AssertionError as exc:
                fails.append(f"{r['data_id']} {r['state']} qa{qid}: {exc}")

        if not args.no_render:
            ref = Image.open(os.path.join(TEST_ROOT, r["image"])).convert("RGBA")
            got = render_board(board).convert("RGBA")
            if ref.size != got.size:
                fails.append(f"{state_rel}: 图片尺寸 {got.size} != 官方 {ref.size}")
            else:
                a = np.asarray(ref, dtype=np.int16)
                b = np.asarray(got, dtype=np.int16)
                diff = np.abs(a - b).max(axis=2)
                stats["render_checked"] += 1
                if diff.max() == 0:
                    stats["render_identical"] += 1
                mean_abs = float(np.abs(a.astype(np.float32) - b.astype(np.float32)).mean())
                frac = float((diff > 8).mean())
                pix["mean_abs"].append(mean_abs)
                pix["frac_gt8"].append(frac)
                pix["max_mean_abs"] = max(pix["max_mean_abs"], mean_abs)
                pix["max_frac_gt8"] = max(pix["max_frac_gt8"], frac)

    # Each state should appear only once in the test set (so that "splitting by state" is meaningful)
    dup = {k: v for k, v in by_state.items() if len({x["data_id"] for x in v}) != len(v)}

    report = {
        "checked_boards": stats["boards"],
        "checked_rows": stats["rows"],
        "deterministic_ok": {k: stats[k] for k in ("qa1", "qa2", "qa5", "qa6")},
        "path_ok": {"qa3": stats["qa3"], "qa4": stats["qa4"]},
        "static_text_ok": {f"qa{k}": v for k, v in sorted(stats["text"].items())},
        "render": {
            "checked": stats["render_checked"],
            "pixel_identical": stats["render_identical"],
            "mean_abs_diff_mean": float(np.mean(pix["mean_abs"])) if pix["mean_abs"] else None,
            "mean_abs_diff_max": pix["max_mean_abs"],
            "frac_pixels_diff_gt8_mean": float(np.mean(pix["frac_gt8"])) if pix["frac_gt8"] else None,
            "frac_pixels_diff_gt8_max": pix["max_frac_gt8"],
        },
        "rows_missing_per_board": dup,
        "failures": fails,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
    with open(args.report, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print(f"棋盘 {stats['boards']} / 题目 {stats['rows']} 条")
    print("  确定性重算通过  qa1={qa1} qa2={qa2} qa5={qa5} qa6={qa6}".format(**stats))
    print("  路径自证通过    qa3={qa3} qa4={qa4}".format(**stats))
    print("  静态文本逐字一致 "
          + " ".join(f"qa{k}={v}" for k, v in sorted(stats["text"].items())))
    if not args.no_render:
        ident = stats["render_identical"]
        n = stats["render_checked"]
        print(f"  渲染逐像素完全一致 {ident}/{n}"
              f"；平均绝对误差均值 {report['render']['mean_abs_diff_mean']:.3f}/255"
              f"（最差 {pix['max_mean_abs']:.3f}）")
        print(f"  明显不同像素占比 均值 {report['render']['frac_pixels_diff_gt8_mean'] * 100:.4f}%"
              f"（最差 {pix['max_frac_gt8'] * 100:.4f}%）")
    if fails:
        print(f"\n失败 {len(fails)} 条：")
        for f in fails[:40]:
            print("  -", f)
    print(f"\n报告: {args.report}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())

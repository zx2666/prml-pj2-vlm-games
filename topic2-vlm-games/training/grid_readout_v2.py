"""V2 controlled follow-up: add dense same-color counting and style randomization.

Changes from V1 (grid_readout.py), and nothing else:
  * New counting tasks on same-color cells that form connected clusters, asking
    for the number of cells, not the number of clusters.  Answers span 1-25 to
    cover the high-count range the Snake error analysis exposed.
  * Rendering style (background, grid line color, cell inset) is randomized
    per chart; one held-out style is reserved for the synthetic validation set
    to measure cross-style transfer.
  * Chart volume doubles to 3,000 images.
Game QA stays exactly the V1 answer-only selection, so any score change is
attributable to the new counting supervision and style coverage.
"""

import argparse
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from prepare import build_prompt, load_exclusions, read_split

SEED = 90211
CHART_IMAGES = 3000
SMOKE_CHART_IMAGES = 2

PALETTE = {
    "red": (217, 56, 52),
    "blue": (55, 101, 196),
    "green": (41, 148, 85),
    "purple": (137, 75, 171),
    "orange": (224, 134, 42),
    "teal": (27, 158, 147),
    "pink": (217, 83, 143),
    "brown": (138, 90, 43),
}

# style = (background, grid line, inset). one reserved for validation.
STYLES = (
    ((255, 255, 255), (90, 90, 90), 0),
    ((255, 255, 255), (0, 0, 0), 2),
    ((244, 241, 232), (120, 120, 120), 0),
    ((238, 242, 246), (90, 90, 90), 3),
    ((247, 247, 247), (0, 0, 0), 2),
    ((235, 240, 235), (120, 120, 120), 0),
    ((255, 255, 252), (60, 60, 60), 1),
    ((245, 240, 238), (110, 110, 110), 3),
)
HELD_OUT_STYLE = ((240, 238, 245), (70, 70, 70), 2)

GRID_SIZES = (10, 11, 12, 13, 14, 15, 16, 18, 20)

PREAMBLES = (
    "This image is a static grid chart. Some cells are filled with colored squares. "
    "Positions use matrix coordinates (x, y), where x is the row index and y is the "
    "column index, counted from 0 in the upper left corner.",
    "This picture shows a static grid with colored squares in some cells. The position "
    "of a square is written as (row, column); both indices start at 0 in the upper "
    "left corner.",
    "The image shows a non-interactive grid chart of colored squares. Row and column "
    "indices start from 0 at the upper left; the first index is the row and the second "
    "is the column.",
    "Here is a static grid chart. A cell position is given as (x, y) with x the row "
    "index and y the column index, counting from the upper left corner, which is (0, 0).",
)
WHERE = (
    "Where is the {color} square in the grid? Answer with its position as (row, column).",
    "What is the position of the {color} square? Answer in (row, column) format.",
    "Give the coordinates of the {color} square in (row, column) format.",
)
COUNT = (
    "How many {color} squares are in the grid?",
    "Count the {color} squares in the grid.",
)
COUNT_DENSE = (
    "How many {color} squares are in the grid? Count every individual square, "
    "including adjacent ones.",
    "Count all {color} squares one by one, including the ones touching each other.",
    "How many cells does the {color} region occupy? Count individual cells.",
)
TOTAL = ("How many colored squares does the grid contain in total?",)
TOPMOST = ("What is the row index of the topmost {color} square?",)
LEFTMOST = ("What is the column index of the leftmost {color} square?",)
ROW_COUNT = ("How many colored squares are in row {row}?",)


def makes_run_of_three(row, col, color, filled):
    for dr, dc in ((0, 1), (1, 0)):
        run = 0
        for sign in (1, -1):
            r, c = row + dr * sign, col + dc * sign
            while filled.get((r, c)) == color:
                run += 1
                r += dr * sign
                c += dc * sign
        if run >= 2:
            return True
    return False


def neighbors(cell):
    r, c = cell
    return ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))


def render_chart(index, rng, style):
    n = rng.choice(GRID_SIZES)
    margin = rng.randint(10, 16)
    step = rng.choice((24, 26, 28, 30, 32))
    while 2 * margin + n * step > 600:
        step -= 2
    size = 2 * margin + n * step
    background, line, inset = style
    image = Image.new("RGB", (size, size), background)
    draw = ImageDraw.Draw(image)
    for i in range(n + 1):
        pos = margin + step * i
        draw.line((pos, margin, pos, margin + step * n), fill=line, width=1)
        draw.line((margin, pos, margin + step * n, pos), fill=line, width=1)

    filled = {}
    counts = {}

    # one sparse unique color for localization questions
    unique_color = rng.choice(list(PALETTE))
    unique_cell = (rng.randrange(n), rng.randrange(n))
    filled[unique_cell] = unique_color
    counts[unique_color] = 1

    # one or two dense connected same-color regions, target totals 3-25
    dense_colors = [c for c in rng.sample(list(PALETTE), 3) if c != unique_color]
    dense_planned = 0
    dense_targets = []
    remaining = rng.randint(6, 12) if rng.random() < 0.35 else rng.randint(13, 25)
    for color in dense_colors[: rng.randint(1, 2)]:
        target = min(remaining, rng.randint(3, 25))
        dense_targets.append((color, target))
        dense_planned += target
        remaining -= target
        if remaining <= 2:
            break
    free = [(r, c) for r in range(n) for c in range(n) if (r, c) not in filled]
    rng.shuffle(free)
    for color, target in dense_targets:
        placed = 0
        for cell in free:
            if placed >= target:
                break
            if filled.get(cell) is not None:
                continue
            region = [cell]
            frontier = deque(neighbors(cell))
            while frontier and len(region) < target:
                nxt = frontier.popleft()
                if not (0 <= nxt[0] < n and 0 <= nxt[1] < n):
                    continue
                if nxt in region or filled.get(nxt) is not None:
                    continue
                region.append(nxt)
                frontier.extend(neighbors(nxt))
            for c2 in region:
                if filled.get(c2) is None:
                    filled[c2] = color
                    placed += 1
        counts[color] = counts.get(color, 0) + placed
    used = {color for color in counts}

    # scattered cells of other colors for variety
    others = [name for name in PALETTE if name not in used]
    if others and rng.random() < 0.9:
        scatter_color = rng.choice(others)
        amount = rng.randint(2, min(20, n))
        for cell in free:
            if amount <= 0:
                break
            if filled.get(cell) is None and not makes_run_of_three(
                cell[0], cell[1], scatter_color, filled
            ):
                filled[cell] = scatter_color
                counts[scatter_color] = counts.get(scatter_color, 0) + 1
                amount -= 1

    for (r, c), color in filled.items():
        x0 = margin + step * c + inset
        y0 = margin + step * r + inset
        draw.rectangle(
            (x0, y0, x0 + step - 2 * inset - 1, y0 + step - 2 * inset - 1),
            fill=PALETTE[color],
        )
    return image, filled, counts, unique_color, unique_cell, n


def chart_questions(counts, filled, unique_color, unique_cell, n, rng):
    questions = []
    r, c = unique_cell
    text = rng.choice(WHERE).format(color=unique_color)
    questions.append((text, f"({r}, {c})"))
    for color, count in counts.items():
        if count == 1:
            continue
        if count in (2, 3) and rng.random() < 0.5:
            text = rng.choice(COUNT).format(color=color)
        else:
            text = rng.choice(COUNT_DENSE).format(color=color)
        questions.append((text, str(count)))
    questions.append((rng.choice(TOTAL), str(sum(counts.values()))))
    for color, count in counts.items():
        if count >= 2 and color != unique_color:
            cells = [cell for cell, name in filled.items() if name == color]
            if rng.random() < 0.4:
                questions.append(
                    (TOPMOST[0].format(color=color), str(min(r0 for r0, _ in cells)))
                )
            if rng.random() < 0.4:
                questions.append(
                    (LEFTMOST[0].format(color=color), str(min(c0 for _, c0 in cells)))
                )
    busy_rows = sorted({r0 for r0, _ in filled})
    if busy_rows:
        row = rng.choice(busy_rows)
        in_row = sum(1 for r0, _ in filled if r0 == row)
        if rng.random() < 0.4:
            questions.append((ROW_COUNT[0].format(row=row), str(in_row)))
    return questions


def chart_example(name, preamble, question, answer, export_root):
    sample = {"question": f"{preamble} {question}", "options": []}
    prompt = build_prompt(sample, "qwen-json")
    target = json.dumps({"answer": answer}, ensure_ascii=False, allow_nan=False)
    return {
        "messages": [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": target},
        ],
        "images": [str(export_root / name)],
    }


def generate_charts(folder, export_root, count, rng):
    records = []
    for index in range(count):
        style = rng.choice(STYLES)
        image, filled, counts, unique_color, unique_cell, n = render_chart(
            index, rng, style
        )
        name = f"gridchart2-{index:05d}.png"
        image.save(folder / name)
        preamble = rng.choice(PREAMBLES)
        questions = chart_questions(counts, filled, unique_color, unique_cell, n, rng)
        picked = rng.sample(questions, min(len(questions), rng.randint(2, 4)))
        for question, answer in picked:
            records.append(chart_example(name, preamble, question, answer, export_root))
    return records


def generate_validation_charts(folder, export_root, count, rng):
    records = []
    for index in range(count):
        image, filled, counts, unique_color, unique_cell, n = render_chart(
            100000 + index, rng, HELD_OUT_STYLE
        )
        name = f"heldout-style-{index:05d}.png"
        image.save(folder / name)
        preamble = rng.choice(PREAMBLES)
        questions = chart_questions(counts, filled, unique_color, unique_cell, n, rng)
        counting = [qa for qa in questions if "How many" in qa[0] or "Count" in qa[0]]
        for question, answer in counting[:2]:
            records.append(chart_example(name, preamble, question, answer, export_root))
    return records


def build(data, out, limit_per_game, chart_images, synthetic_val):
    rng = random.Random(SEED)
    forbidden = load_exclusions()
    train_records = []
    val_records = []
    report = {"games": {}}
    for game, dirname in (("sokoban", "sokoban-v1"), ("maze", "maze-train")):
        root = (data / dirname).resolve(strict=True)
        train, train_ids, train_states, train_stats = read_split(
            root, "train", game, forbidden, "answer"
        )
        val, val_ids, val_states, val_stats = read_split(
            root, "val", game, forbidden, "answer"
        )
        if train_states & val_states or train_ids & val_ids:
            raise ValueError(f"Training and validation overlap for {game}")
        if limit_per_game is not None:
            train = train[:limit_per_game]
            val = val[:limit_per_game]
        train_records.extend(train)
        val_records.extend(val)
        report["games"][game] = {
            "train": train_stats,
            "val": val_stats,
            "split_overlap": 0,
        }

    with TemporaryDirectory(prefix=".role03-", dir=out.parent) as temp:
        staging = Path(temp) / "dataset"
        charts = staging / "charts"
        charts.mkdir(parents=True)
        chart_records = generate_charts(charts, out / "charts", chart_images, rng)
        rng.shuffle(train_records)
        train_records.extend(chart_records)
        rng.shuffle(train_records)
        synth_val_records = []
        if synthetic_val:
            synth_val_records = generate_validation_charts(
                charts, out / "charts", 120, rng
            )
        audit = {
            "limit_per_game": limit_per_game,
            "arm": "readout-v2",
            "train": len(train_records),
            "val": len(val_records),
            "synthetic_chart_images": chart_images,
            "synthetic_chart_questions": len(chart_records),
            "synthetic_validation_questions": len(synth_val_records),
            "held_out_style": list(HELD_OUT_STYLE[0]),
            "seed": SEED,
            "official_state_overlap": 0,
            "supervision": "answer",
            "games": report["games"],
        }
        audit["dev_sha256"] = sha256(
            json.dumps(val_records, sort_keys=True).encode("utf-8")
        ).hexdigest()
        with (staging / "train.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
            for record in train_records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        with (staging / "val.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
            for record in val_records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        with (staging / "synthetic-val.jsonl").open(
            "w", encoding="utf-8", newline="\n"
        ) as handle:
            for record in synth_val_records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        (staging / "data-audit.json").write_text(
            json.dumps(audit, indent=2, sort_keys=True), encoding="utf-8"
        )
        staging.rename(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=None, help="Smoke data only")
    parser.add_argument("--charts", type=int, default=CHART_IMAGES)
    parser.add_argument(
        "--synthetic-val", action="store_true",
        help="Emit held-out-style counting questions for cross-style analysis",
    )
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.limit is not None and args.charts == CHART_IMAGES:
        args.charts = SMOKE_CHART_IMAGES
    args.output.parent.mkdir(parents=True, exist_ok=True)
    build(
        args.data.resolve(strict=True),
        args.output.resolve(),
        args.limit,
        args.charts,
        args.synthetic_val,
    )

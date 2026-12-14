"""Answer-only game QA plus synthetic static grid-readout QA for perception transfer.

The synthetic charts are non-game images: colored squares placed on a static
grid with no entities, rules, motion or states.  They train two skills that the
Snake error analysis and the GridProbe literature identify as transferable
readout abilities: locating a colored cell by its matrix coordinates and
counting cells of one color.
"""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from prepare import build_prompt, load_exclusions, read_split

SEED = 73421
CHART_IMAGES = 1500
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
BACKGROUNDS = (
    (255, 255, 255),
    (244, 241, 232),
    (238, 242, 246),
    (247, 247, 247),
    (235, 240, 235),
)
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


def render_chart(index, rng):
    n = rng.choice(GRID_SIZES)
    margin = rng.randint(10, 16)
    step = rng.choice((24, 26, 28, 30, 32))
    while 2 * margin + n * step > 600:
        step -= 2
    size = 2 * margin + n * step
    image = Image.new("RGB", (size, size), rng.choice(BACKGROUNDS))
    draw = ImageDraw.Draw(image)
    line = rng.choice(((90, 90, 90), (0, 0, 0), (120, 120, 120)))
    for i in range(n + 1):
        pos = margin + step * i
        draw.line((pos, margin, pos, margin + step * n), fill=line, width=1)
        draw.line((margin, pos, margin + step * n, pos), fill=line, width=1)

    density = rng.randint(8, max(9, min(60, (n * n) // 3)))
    cells = rng.sample([(r, c) for r in range(n) for c in range(n)], density)
    unique_colors = rng.sample(list(PALETTE), 2)
    filled = {}
    for color in unique_colors:
        filled[cells.pop()] = color
    others = [name for name in PALETTE if name not in unique_colors]
    for cell in cells:
        for _ in range(20):
            color = rng.choice(others)
            if not makes_run_of_three(cell[0], cell[1], color, filled):
                break
        filled[cell] = color

    inset = rng.choice((0, 2, 3))
    for (r, c), color in filled.items():
        x0 = margin + step * c + inset
        y0 = margin + step * r + inset
        draw.rectangle(
            (x0, y0, x0 + step - 2 * inset - 1, y0 + step - 2 * inset - 1),
            fill=PALETTE[color],
        )
    return image, filled, unique_colors, n


def chart_questions(filled, unique_colors, n, rng):
    questions = []
    for color in unique_colors:
        (r, c) = next(cell for cell, name in filled.items() if name == color)
        text = rng.choice(WHERE).format(color=color)
        questions.append((text, f"({r}, {c})"))
    counts = Counter(filled.values())
    for color, count in counts.items():
        if count <= 35 and rng.random() < 0.8:
            text = rng.choice(COUNT).format(color=color)
            questions.append((text, str(count)))
    questions.append((rng.choice(TOTAL), str(len(filled))))
    for color, count in counts.items():
        if count >= 2 and color not in unique_colors:
            cells = [cell for cell, name in filled.items() if name == color]
            if rng.random() < 0.6:
                top = min(r for r, _ in cells)
                questions.append((TOPMOST[0].format(color=color), str(top)))
            if rng.random() < 0.6:
                left = min(c for _, c in cells)
                questions.append((LEFTMOST[0].format(color=color), str(left)))
    busy_rows = sorted({r for r, _ in filled})
    for row in rng.sample(busy_rows, min(2, len(busy_rows))):
        in_row = sum(1 for r, _ in filled if r == row)
        if rng.random() < 0.5:
            questions.append((ROW_COUNT[0].format(row=row), str(in_row)))
    return questions


def chart_example(image, name, preamble, question, answer, export_root):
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
        image, filled, unique_colors, n = render_chart(index, rng)
        name = f"gridchart-{index:05d}.png"
        image.save(folder / name)
        preamble = rng.choice(PREAMBLES)
        questions = chart_questions(filled, unique_colors, n, rng)
        picked = rng.sample(questions, min(len(questions), rng.randint(2, 4)))
        for question, answer in picked:
            records.append(chart_example(image, name, preamble, question, answer, export_root))
    return records


def build(data, out, limit_per_game, chart_images):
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
        audit = {
            "limit_per_game": limit_per_game,
            "arm": "readout",
            "train": len(train_records),
            "val": len(val_records),
            "synthetic_chart_images": chart_images,
            "synthetic_chart_questions": len(chart_records),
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
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.limit is not None and args.charts == CHART_IMAGES:
        args.charts = SMOKE_CHART_IMAGES
    args.output.parent.mkdir(parents=True, exist_ok=True)
    build(args.data.resolve(strict=True), args.output.resolve(), args.limit, args.charts)

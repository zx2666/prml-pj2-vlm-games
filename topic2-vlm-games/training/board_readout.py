"""Mix board-reading supervision into the fresh-board stage using only audited images."""
import argparse
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from prepare import dataset_file


def add_question(image, question, answer):
    return {"images": [str(image)], "messages": [
        {"role": "user", "content": question + '\nReturn your answer in JSON with the key "answer".'},
        {"role": "assistant", "content": json.dumps({"answer": answer})}]}


def add_board(root, row, rng):
    image = dataset_file(root, row["image"])
    state = json.loads(dataset_file(root, row["state"]).read_text())
    game = row["game_name"]
    if game == "maze":
        grid = state["maze"]
        player = tuple(state["playerPosition"])
        symbols = ".#PG"
        legend = ". floor, # wall, P player, G goal"
    else:
        grid = state["grid"]
        player = (state["player"]["y"], state["player"]["x"])
        symbols = ".#BT*P+"
        legend = ". floor, # wall, B box, T target, * box on target, P player, + player on target"
    height, width = len(grid), len(grid[0])
    board = ["".join(symbols[v] for v in line) for line in grid]
    y, x = player
    if board[y][x] not in "P+":
        raise ValueError(f"Player and grid disagree: {image}")
    directions = ["above", "below", "left", "right"]
    neighbors = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    labels = [board[y+dy][x+dx] if 0 <= y+dy < height and 0 <= x+dx < width else "outside"
              for dy, dx in neighbors]
    r = rng.randrange(1, height - 1)
    yield add_question(image, f"Read row {r} of the board from left to right. Count rows from 0 at the top. Use {legend}. Give one string.", board[r])
    yield add_question(image, f"Read the four cells touching the player, in the order {', '.join(directions)}. Use {legend}, or outside. Give a list of four strings.", labels)
    if rng.random() < .5:
        yield add_question(image, f"Read the whole board from top to bottom. Use {legend}. Give a list with one string per row.", board)
    else:
        yield add_question(image, "Locate the player on the board. Give [column, row], counting both coordinates from 0 at the upper left.", [x, y])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("sft", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output")
    rng = random.Random(20261215)
    original = [json.loads(line) for line in (args.sft / "train.jsonl").read_text().splitlines()]
    permitted = {item["images"][0] for item in original}
    train = rng.sample(original, len(original) * 2 // 3)
    counts = {}
    for game in ("sokoban", "maze"):
        root = (args.data / ("fresh-" + game)).resolve()
        used = set()
        for row in json.loads((root / "data.json").read_text()):
            image = str(dataset_file(root, row["image"]))
            if image not in permitted or image in used:
                continue
            used.add(image)
            train.extend(add_board(root, row, rng))
        if not used:
            raise ValueError(f"No eligible {game} boards")
        counts[game] = len(used)
    rng.shuffle(train)
    with TemporaryDirectory(dir=args.output.parent) as tmp:
        out = Path(tmp) / "data"
        out.mkdir()
        with (out / "train.jsonl").open("w") as f:
            for row in train:
                print(json.dumps(row, ensure_ascii=False), file=f)
        (out / "val.jsonl").write_bytes((args.sft / "val.jsonl").read_bytes())
        audit = json.loads((args.sft / "data-audit.json").read_text())
        audit.update(parent_train_rows=len(original), retained_qa=len(original)*2//3,
                     readout_boards=counts, readout_seed=20261215)
        audit["written"]["train"] = len(train)
        (out / "data-audit.json").write_text(json.dumps(audit, indent=2))
        out.rename(args.output)


if __name__ == "__main__":
    main()

"""Create matched image and ASCII supervision from audited Sokoban and Maze states."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from prepare import dataset_file, load_exclusions
from refinement import rows
from spatial_transfer import example, game_example
from state_skills import GAMES, board_questions

SEED = 20417


def text_board(game, state):
    if game == "maze":
        grid = state["maze"]
        symbols = ".#PG"
        legend = ". floor, # wall, P player, G goal."
    else:
        grid = state["grid"]
        symbols = ".#BT*P+"
        legend = ". floor, # wall, B box, T target, * box on target, P player, + player on target."
    return legend + "\n" + "\n".join("".join(symbols[value] for value in line) for line in grid)


def make(data, output):
    rng = random.Random(SEED)
    forbidden = load_exclusions()
    train, validation = [], []
    counts = Counter()
    for game, directory in GAMES.items():
        root = (data / directory).resolve()
        train_rows = list(rows(root, "train.json"))
        val_rows = list(rows(root, "val.json"))
        train_states = {key for _, key in train_rows}
        val_states = {key for _, key in val_rows}
        if train_states & val_states or (train_states | val_states) & forbidden:
            raise ValueError(f"State overlap for {game}")
        boards = {}
        for row, key in train_rows:
            if row["game_name"] != game:
                raise ValueError(f"Unexpected game in {game} split")
            boards.setdefault(key, row)
        chosen = rng.sample(list(boards.values()), min(600, len(boards)))
        for row in chosen:
            state_path = dataset_file(root, row["state"])
            state = json.loads(state_path.read_text())
            image = dataset_file(root, row["image"])
            ascii_board = text_board(game, state)
            for skill, question, answer in rng.sample(board_questions(game, state, rng), 2):
                query = question + '\nReturn a JSON object with key "answer".'
                visual = example(image, "<image>\n" + query, answer)
                text = {
                    "messages": [
                        {"role": "user", "content": ascii_board + "\n\n" + query},
                        visual["messages"][-1].copy(),
                    ]
                }
                train.extend((visual, text))
                counts[f"{game}/{skill}"] += 1
        replay = rng.sample(train_rows, 900)
        train.extend(game_example(root, row, 0) for row, _ in replay)
        validation.extend(game_example(root, row, 0) for row, _ in val_rows)
    rng.shuffle(train)
    for name, records in (("train", train), ("val", validation)):
        with (output / f"{name}.jsonl").open("w", encoding="utf8") as handle:
            for record in records:
                print(json.dumps(record, ensure_ascii=False), file=handle)
    audit = {"seed": SEED, "limit_per_game": None, "train": len(train), "val": len(validation),
             "paired_questions": dict(counts), "replay": 1800, "official_state_overlap": 0,
             "validation_sha256": sha256((output / "val.jsonl").read_bytes()).hexdigest()}
    (output / "data-audit.json").write_text(json.dumps(audit, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output directory")
    with TemporaryDirectory(dir=args.output.parent) as temporary:
        staging = Path(temporary) / "data"
        staging.mkdir()
        make(args.data, staging)
        staging.rename(args.output)

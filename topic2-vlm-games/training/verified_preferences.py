"""Build DPO pairs from program-labeled state questions, with no additional images."""
import argparse
from ast import literal_eval
from collections import Counter
import json
from pathlib import Path
import random

from state_skills import MOVES, GAMES, board_questions, offset
from refinement import rows
from prepare import dataset_file, load_exclusions


def counterexample(state, game, question, answer):
    if isinstance(answer, str) and answer in {"yes", "no"}:
        return "no" if answer == "yes" else "yes"
    if isinstance(answer, str):
        row, col = literal_eval(answer)
        if "attempted moves" not in question:
            return str((col, row)) if row != col else None
        if game == "maze":
            start = tuple(state["playerPosition"])
        else:
            start = state["player"]["y"], state["player"]["x"]
        moves = question.split("moves in order: ", 1)[1].removesuffix("?").split(", ")
        end = start
        for move in moves:
            end = offset(end, MOVES[move])
        grid = state["maze"] if game == "maze" else state["grid"]
        if 0 <= end[0] < len(grid) and 0 <= end[1] < len(grid[0]) and end != (row, col):
            return str(end)
        return None
    if "wall cells" in question:
        grid = state["maze"] if game == "maze" else state["grid"]
        return sum(cell == 1 for line in grid for cell in line)
    if "fewest moves" in question:
        goal_str = question.split("needed to reach ", 1)[1].split(" from the player", 1)[0]
        target_row, target_col = literal_eval(goal_str)
        row, col = state["playerPosition"]
        return abs(row - target_row) + abs(col - target_col)
    if "boxes are on target" in question:
        targets = {(p["x"], p["y"]) for p in state["targets"]}
        return sum((p["x"], p["y"]) in targets for p in state["boxes"])
    return None


def collect(data):
    rng = random.Random(83107)
    forbidden = load_exclusions()
    result = {"train": [], "val": []}
    counts = Counter()
    for game, name in GAMES.items():
        root = (data / name).resolve()
        parts = {split: list(rows(root, split + ".json")) for split in result}
        train, val = ({state for _, state in parts[split]} for split in result)
        if train & val or (train | val) & forbidden:
            raise ValueError(f"State overlap for {game}")
        for split, part in parts.items():
            boards = {key: row for row, key in part}
            cap = 220 if split == "train" else 30
            for row in rng.sample(list(boards.values()), min(cap, len(boards))):
                state = json.loads(dataset_file(root, row["state"]).read_text())
                image = str(dataset_file(root, row["image"]))
                for skill, question, correct in board_questions(game, state, rng):
                    rejected = counterexample(state, game, question, correct)
                    if rejected is None or rejected == correct:
                        continue
                    prompt = '<image>\n' + question + '\nReturn a JSON object with key "answer".'
                    result[split].append({
                        "images": [image],
                        "messages": [{"role": "user", "content": prompt},
                                     {"role": "assistant", "content": json.dumps({"answer": correct})}],
                        "rejected_response": json.dumps({"answer": rejected}),
                    })
                    counts[f"{split}/{game}/{skill}"] += 1
    for records in result.values():
        rng.shuffle(records)
    return result, counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    pairs, counts = collect(args.data)
    args.output.mkdir()
    for split, records in pairs.items():
        with (args.output / f"{split}.jsonl").open("x") as handle:
            for record in records:
                print(json.dumps(record), file=handle)
    (args.output / "audit.json").write_text(json.dumps(dict(counts), indent=2))

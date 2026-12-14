"""Generate verified visual perception and state-transition QA from allowed game boards."""
import argparse
from collections import Counter, deque
from hashlib import sha256
import json
from pathlib import Path
import random
import shutil
from tempfile import TemporaryDirectory

from prepare import dataset_file, load_exclusions
from refinement import rows
from spatial_transfer import example, game_example

SEED = 73109
MOVES = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
GAMES = {"sokoban": "sokoban-v1", "maze": "maze-train"}


def offset(position, delta):
    return position[0] + delta[0], position[1] + delta[1]


def inside(grid, position):
    row, col = position
    return 0 <= row < len(grid) and 0 <= col < len(grid[0])


def step(grid, player, boxes, direction):
    """Apply one Maze or Sokoban move, including pushes and blocked moves."""
    delta = MOVES[direction]
    destination = offset(player, delta)
    if not inside(grid, destination) or grid[destination[0]][destination[1]] == 1:
        return player, boxes
    if destination in boxes:
        beyond = offset(destination, delta)
        if not inside(grid, beyond) or grid[beyond[0]][beyond[1]] == 1 or beyond in boxes:
            return player, boxes
        boxes = (boxes - {destination}) | {beyond}
    return destination, boxes


def shortest(grid, start, goal):
    """Shortest legal Maze path length, or -1 when the goal is unreachable."""
    queue = deque([(start, 0)])
    seen = {start}
    while queue:
        position, distance = queue.popleft()
        if position == goal:
            return distance
        for direction in MOVES:
            next_pos, _ = step(grid, position, frozenset(), direction)
            if next_pos not in seen:
                seen.add(next_pos)
                queue.append((next_pos, distance + 1))
    return -1


def board_questions(game, state, rng):
    if game == "maze":
        grid = state["maze"]
        player = tuple(state["playerPosition"])
        targets = [tuple(state["endPosition"])]
        boxes = frozenset()
        legend = "This is Maze. Red circle is the player, green is the goal, blue cells are walls."
    else:
        grid = state["grid"]
        player = state["player"]["y"], state["player"]["x"]
        targets = [(cell["y"], cell["x"]) for cell in state["targets"]]
        boxes = frozenset((cell["y"], cell["x"]) for cell in state["boxes"])
        legend = "This is Sokoban. The cartoon person is the player, boxes can be pushed, X marks targets, and brown tiles are walls."
    legend += " Coordinates are (row, column), starting at 0 in the upper left. A blocked move leaves the player in place."
    wall_count = sum(cell == 1 for row in grid[1:-1] for cell in row[1:-1])
    move_sequence = rng.choices(list(MOVES), k=rng.choice((2, 3, 4, 5)))
    end, moved_boxes = player, boxes
    for direction in move_sequence:
        end, moved_boxes = step(grid, end, moved_boxes, direction)
    direction = rng.choice(list(MOVES))
    neighbor = offset(player, MOVES[direction])
    wall = not inside(grid, neighbor) or grid[neighbor[0]][neighbor[1]] == 1
    questions = [
        ("Target Perception", "Where is the player now?", str(player)),
        ("Target Perception", "How many wall cells are inside the outermost row and column borders?", wall_count),
        ("Target Perception", f"Is the cell immediately {direction} of the player a wall or outside the board? Answer yes or no.", "yes" if wall else "no"),
        ("State Prediction", f"Where will the player end after these attempted moves in order: {', '.join(move_sequence)}?", str(end)),
    ]
    if game == "maze":
        alternate_goals = [(r, c) for r in range(1, len(grid) - 1) for c in range(1, len(grid[r]) - 1)]
        goal = targets[0] if rng.random() < 0.72 else rng.choice(alternate_goals)
        distance = -1 if grid[goal[0]][goal[1]] == 1 else shortest(grid, player, goal)
        questions.append(("Strategy Optimization", f"What is the fewest moves needed to reach {goal} from the player? Give -1 if unreachable.", distance))
    else:
        questions.append(("State Prediction", f"After these attempted moves in order: {', '.join(move_sequence)}, how many boxes are on target cells?", len(moved_boxes.intersection(targets))))
    return [(skill, f"{legend}\n{question}", answer) for skill, question, answer in questions]


def export(data, output):
    rng = random.Random(SEED)
    forbidden = load_exclusions()
    train, val, probe = [], [], []
    counts = Counter()
    for game, name in GAMES.items():
        root = (data / name).resolve()
        splits = {k: list(rows(root, f"{k}.json")) for k in ("train", "val")}
        train_keys, val_keys = ({key for _, key in splits[k]} for k in ("train", "val"))
        if train_keys & val_keys or (train_keys | val_keys) & forbidden:
            raise ValueError(f"State overlap in {game}")
        for split, items in splits.items():
            selected = {}
            for row, key in items:
                if row["game_name"] != game:
                    raise ValueError(f"Unexpected game in {root}")
                selected.setdefault(key, row)
                destination = train if split == "train" else val
                destination.append(game_example(root, row, 0))
            for number, row in enumerate(selected.values()):
                image = dataset_file(root, row["image"])
                state = json.loads(dataset_file(root, row["state"]).read_text())
                questions = board_questions(game, state, rng)
                if split == "train":
                    for skill, question, answer in rng.sample(questions, 2):
                        prompt = '<image>\n' + question + '\nReturn a JSON object with key "answer".'
                        train.append(example(image, prompt, answer))
                        counts[f"{game}/{skill}"] += 1
                else:
                    relative = Path("images") / game / f"{number:04d}.png"
                    dest = output / "probes" / relative
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(image, dest)
                    for qid, (skill, question, answer) in enumerate(questions, 1):
                        probe.append({"game_name": game, "image": relative.as_posix(),
                                      "data_id": f"probe-{game}-{number}-{qid}", "question_id": 100 + qid,
                                      "question": question, "question_description": skill,
                                      "qa_type": skill, "answer": answer})
    rng.shuffle(train)
    sft = output / "sft"
    sft.mkdir()
    for name, records in (("train", train), ("val", val)):
        with (sft / f"{name}.jsonl").open("w", encoding="utf8") as handle:
            for item in records:
                print(json.dumps(item, ensure_ascii=False), file=handle)
    audit = {"limit_per_game": None, "seed": SEED, "train": len(train), "val": len(val),
             "auxiliary_question_counts": dict(counts), "official_state_overlap": 0}
    (sft / "data-audit.json").write_text(json.dumps(audit, indent=2))
    probes = output / "probes"
    (probes / "games_data_test.json").write_text(json.dumps(probe), encoding="utf8")
    hashes = {file.relative_to(probes).as_posix(): sha256(file.read_bytes()).hexdigest()
              for file in sorted(probes.rglob("*")) if file.is_file()}
    (probes / "manifest.json").write_text(json.dumps({"split": "in-domain diagnostics", "files": hashes}))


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
        export(args.data, staging)
        staging.rename(args.output)

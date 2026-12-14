"""Prepare separately fingerprinted validation data and fresh-board refinement data."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import shutil
from tempfile import TemporaryDirectory

from prepare import build_prompt, dataset_file, load_exclusions, state_key


def rows(root, annotation):
    content = json.loads((root / annotation).read_text())
    states = {}
    for row in content:
        name = row["state"]
        if name not in states:
            state = json.loads(dataset_file(root, name).read_text())
            states[name] = state_key(row["game_name"], state)
        yield row, states[name]


def target(row):
    analysis = row["analysis"].strip()
    # Maze generators emit a complete traversal log before summarizing the route.
    # Keep the exact route and the actual direction changes, dropping repeated no-op text.
    if row["game_name"] == "maze" and row["question_id"] == 3:
        analysis = analysis.split("Therefore, the right sequence of movements are: ")[-1]
    if row["game_name"] == "maze" and row["question_id"] == 4:
        analysis = "\n".join(line for line in analysis.splitlines()
                             if "Therefore, the path is:" in line or "Turn detected:" in line
                             or "In summary," in line)
    return analysis + "\n" + json.dumps({"answer": row["answer"]}, ensure_ascii=False)


def record(row, root):
    return {"images": [str(dataset_file(root, row["image"]))],
            "messages": [{"role": "user", "content": build_prompt(row, "qwen-json")},
                         {"role": "assistant", "content": target(row)}]}


def prepare(data, output, mode):
    rng = random.Random(20261214)
    forbidden = load_exclusions()
    train, validation, annotations = [], [], []
    counts = Counter()
    for game, name in (("sokoban", "sokoban-v1"), ("maze", "maze-train")):
        root = (data / name).resolve()
        original = list(rows(root, "train.json"))
        heldout = list(rows(root, "val.json"))
        seen = {key for _, key in original}
        val_states = {key for _, key in heldout}
        if seen & val_states or (seen | val_states) & forbidden:
            raise ValueError(f"Original splits overlap for {game}")
        for row, _ in heldout:
            if mode == "dev":
                image = dataset_file(root, row["image"])
                relative = Path(game) / row["image"]
                dest = output / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists():
                    shutil.copyfile(image, dest)
                annotations.append(dict(row, image=relative.as_posix()))
            else:
                validation.append(record(row, root))
        if mode == "dev":
            continue
        fresh = (data / ("fresh-" + game)).resolve()
        first_board = {}
        for row, key in rows(fresh, "data.json"):
            if key in seen or key in val_states or key in forbidden:
                counts[game + "_overlap_rows_dropped"] += 1
                continue
            if first_board.setdefault(key, row["state"]) != row["state"]:
                continue
            train.append(record(row, fresh))
            counts[game + "_fresh_rows"] += 1
        if not first_board:
            raise ValueError(f"No new boards for {game}")
        counts[game + "_fresh_boards"] = len(first_board)
        replay = rng.sample(original, len(original) // 5)
        train.extend(record(row, root) for row, _ in replay)
        counts[game + "_replay_rows"] = len(replay)
    if mode == "dev":
        (output / "games_data_test.json").write_text(json.dumps(annotations))
        hashes = {p.relative_to(output).as_posix(): sha256(p.read_bytes()).hexdigest()
                  for p in sorted(output.rglob("*")) if p.is_file()}
        (output / "manifest.json").write_text(json.dumps({"split": "in-domain development", "files": hashes}))
        return
    for split, items in (("train", train), ("val", validation)):
        rng.shuffle(items)
        with (output / (split + ".jsonl")).open("w") as f:
            for item in items:
                print(json.dumps(item, ensure_ascii=False), file=f)
    audit = dict(counts, limit_per_game=None, seed=20261214,
                 written={"train": len(train), "val": len(validation)})
    (output / "data-audit.json").write_text(json.dumps(audit, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("dev", "train"))
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output directory")
    with TemporaryDirectory(dir=args.output.parent) as tmp:
        staging = Path(tmp) / "data"
        staging.mkdir()
        prepare(args.data, staging, args.mode)
        staging.rename(args.output)

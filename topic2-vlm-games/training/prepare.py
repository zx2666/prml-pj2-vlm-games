"""Validate both domain splits and convert them to the ms-swift SFT schema."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

TOPIC = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOPIC / "evaluation"), str(TOPIC / "generators")]
from infer import build_prompt
from state_guard import load_exclusions, state_key


def dataset_file(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Not a dataset file under {root}: {relative}")
    return path


def read_split(root, split, game, forbidden, supervision):
    annotation = root / f"{split}.json"
    content = annotation.read_bytes()
    rows = json.loads(content)
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"Empty or invalid split: {annotation}")
    states = {}
    sample_ids = set()
    types = Counter()
    records = []
    for row in rows:
        sample_id = row["data_id"]
        if row["game_name"] != game or sample_id in sample_ids:
            raise ValueError(f"Unexpected game or repeated ID in {annotation}: {sample_id}")
        sample_ids.add(sample_id)
        relative_state = row["state"]
        if relative_state not in states:
            state = dataset_file(root, relative_state).read_text(encoding="utf-8")
            states[relative_state] = state_key(game, json.loads(state))
        if states[relative_state] in forbidden:
            raise ValueError(f"Official test state in {annotation}: {sample_id}")
        image = dataset_file(root, row["image"])
        answer = row["answer"]
        if answer is None or not str(answer).strip():
            raise ValueError(f"Empty reference answer: {sample_id}")
        explanation = (row.get("analysis") or "").strip()
        target = json.dumps({"answer": answer}, ensure_ascii=False, allow_nan=False)
        if supervision == "reasoning" and explanation:
            target = f"{explanation}\n{target}"
        records.append({
            "messages": [
                {"role": "user", "content": build_prompt(row, "qwen-json")},
                {"role": "assistant", "content": target},
            ],
            "images": [str(image)],
        })
        types[row["qa_type"]] += 1
    report = {
        "annotation_sha256": hashlib.sha256(content).hexdigest(),
        "questions": len(rows),
        "unique_boards": len(set(states.values())),
        "question_types": dict(types),
    }
    return records, sample_ids, set(states.values()), report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sokoban", required=True, type=Path)
    parser.add_argument("--maze", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--supervision", choices=("reasoning", "answer"), default="reasoning")
    parser.add_argument("--limit-per-game", type=int, help="Smoke data only, after auditing full input")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.limit_per_game is not None and args.limit_per_game < 1:
        parser.error("--limit-per-game must be positive")
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")

    forbidden = load_exclusions()
    rng = random.Random(args.seed)
    combined = {"train": [], "val": []}
    report = {
        "seed": args.seed,
        "supervision": args.supervision,
        "limit_per_game": args.limit_per_game,
        "official_test_overlap": 0,
        "games": {},
    }
    for game, root in (("sokoban", args.sokoban), ("maze", args.maze)):
        root = root.resolve(strict=True)
        train, train_ids, train_states, train_stats = read_split(
            root, "train", game, forbidden, args.supervision
        )
        val, val_ids, val_states, val_stats = read_split(
            root, "val", game, forbidden, args.supervision
        )
        if train_states & val_states or train_ids & val_ids:
            raise ValueError(f"Training and validation overlap for {game}")
        report["games"][game] = {"train": train_stats, "val": val_stats, "split_overlap": 0}
        for split, records in (("train", train), ("val", val)):
            rng.shuffle(records)
            combined[split].extend(records[:args.limit_per_game])

    report["written"] = {split: len(records) for split, records in combined.items()}
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".role03-", dir=output.parent) as temp:
        staging = Path(temp) / "dataset"
        staging.mkdir()
        for split, records in combined.items():
            rng.shuffle(records)
            with (staging / f"{split}.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
                for row in records:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        report_text = json.dumps(report, indent=2)
        (staging / "data-audit.json").write_text(report_text + "\n", encoding="utf-8")
        staging.rename(output)
    print(report_text)


if __name__ == "__main__":
    main()

"""Freeze the grid-readout candidate against the answer-only sibling by dev accuracy."""

import csv
import json
from pathlib import Path
import sys


def main():
    root = Path(sys.argv[1])
    arms = tuple(sys.argv[2:]) or ("dev-answer-only", "dev-candidate")
    if len(arms) != 2:
        raise SystemExit("Provide exactly two dev arm names: baseline candidate")
    scores = {}
    manifests = []
    for arm in arms:
        run = root / arm
        protocol = json.loads((run / "protocol.json").read_text(encoding="utf-8"))
        completed = json.loads((run / "completion.json").read_text(encoding="utf-8"))
        if completed["status"] != "completed" or not completed["full_test"]:
            raise SystemExit(f"Incomplete development set: {arm}")
        manifests.append(protocol["test_manifest_sha256"])
        with (run / "evaluation" / "by_game.csv").open() as handle:
            rows = list(csv.DictReader(handle))
        games = {r["game_name"]: [int(r["correct"]), int(r["samples"])] for r in rows}
        if {name: value[1] for name, value in games.items()} != {"maze": 540, "sokoban": 653}:
            raise SystemExit(f"Unexpected validation split: {games}")
        if any(int(r["inference_errors"]) for r in rows):
            raise SystemExit(f"Inference errors in {arm}")
        scores[arm] = {
            "games": games,
            "model": protocol["model"],
            "macro_accuracy": sum(c / n for c, n in games.values()) / len(games),
        }
    if len(set(manifests)) != 1:
        raise SystemExit("The two validation manifests differ")
    winner = max(arms, key=lambda arm: scores[arm]["macro_accuracy"])
    print(
        json.dumps(
            {
                "winner": winner,
                "model": scores[winner]["model"],
                "dev_manifest_sha256": manifests[0],
                "scores": scores,
                "rule": "higher mean per-game dev accuracy; ties keep the first-listed arm",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

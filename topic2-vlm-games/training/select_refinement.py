"""Freeze the model using mean per-game development accuracy."""
import csv
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
scores = {}
manifests = []
arms = ["dev-original", "dev-candidate", *sys.argv[2:]]
for arm in arms:
    run = root / arm
    protocol = json.loads((run / "protocol.json").read_text())
    completed = json.loads((run / "completion.json").read_text())
    if completed["status"] != "completed" or not completed["full_test"]:
        raise ValueError(f"Incomplete development set: {arm}")
    manifests.append(protocol["test_manifest_sha256"])
    with (run / "evaluation/by_game.csv").open() as f:
        rows = list(csv.DictReader(f))
    games = {r["game_name"]: [int(r["correct"]), int(r["samples"])] for r in rows}
    if {g: v[1] for g, v in games.items()} != {"maze": 540, "sokoban": 653}:
        raise ValueError(f"Unexpected validation split: {games}")
    if any(int(r["inference_errors"]) for r in rows):
        raise ValueError(f"Inference errors in {arm}")
    scores[arm] = {"games": games, "model": protocol["model"],
                   "macro_accuracy": sum(c / n for c, n in games.values()) / len(games)}
if len(set(manifests)) != 1:
    raise ValueError("The two validation manifests differ")
winner = max(scores, key=lambda arm: scores[arm]["macro_accuracy"])
print(json.dumps({"winner": winner, "model": scores[winner]["model"],
                  "dev_manifest_sha256": manifests[0], "scores": scores}, indent=2))

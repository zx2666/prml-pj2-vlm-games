"""Summarize three frozen models on matching official test questions."""
import json
from pathlib import Path
import sys

from scipy.stats import binomtest

root = Path(sys.argv[1])
arms = ("baseline", "reasoning", "answer-only")
games = ("sokoban", "maze", "snake")
for arm in arms:
    marker = json.loads((root / arm / "completion.json").read_text())
    if not marker["full_test"] or marker["status"] != "completed":
        raise ValueError(f"Incomplete evaluation: {arm}")

print("Official accuracy and paired differences, in percentage points.\n")
print("| Game | N | Base | Reasoning + answer | Answer only | Difference (reasoning minus answer only) | Reasoning alone correct | Answer-only alone correct |")
print("|---|---:|---:|---:|---:|---:|---:|---:|")
for game in games:
    paired = {}
    for arm in arms:
        path = root / arm / "evaluation" / game / "samples.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        scores = {row["uid"]: row["correct"] for row in rows}
        if not rows or len(scores) != len(rows):
            raise ValueError(f"Empty or duplicated items: {path}")
        paired[arm] = scores
    baseline, reasoning, answer = (paired[arm] for arm in arms)
    if not baseline.keys() == reasoning.keys() == answer.keys():
        raise ValueError(f"Mismatched questions: {game}")
    n = len(answer)
    rates = [100 * sum(paired[arm].values()) / n for arm in arms]
    wins = sum(reasoning[k] and not answer[k] for k in answer)
    losses = sum(answer[k] and not reasoning[k] for k in answer)
    print(f"| {game} | {n} | {rates[0]:.2f}% | {rates[1]:.2f}% | {rates[2]:.2f}% | {rates[1]-rates[2]:+.2f} | {wins} | {losses} |")
    if game == "snake":
        p = binomtest(wins, wins + losses, p=0.5).pvalue if wins + losses else 1.0
        print(f"\nSnake paired exact McNemar p = {p:.4g} (two-sided, question-level).")
print("\nSingle training seed. The arms use the same examples and update budget, but different target lengths. Snake is reserved for frozen-model analysis.")

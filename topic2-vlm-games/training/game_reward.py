"""Score sampled completions using the course extractor and the training reference."""
import json
from pathlib import Path
import sys

from swift.rewards import ORM, orms

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from answers import answer_details


class GameCorrectness(ORM):
    def __call__(self, completions, solution, **kwargs):
        rewards = []
        for text, encoded in zip(completions, solution, strict=True):
            item = json.loads(encoded)
            if item["game_name"] not in ("sokoban", "maze"):
                raise ValueError("Unexpected game in training reward")
            result = answer_details(dict(item, response=text))
            rewards.append(float(result["correct"]))
        return rewards


orms["game_correctness"] = GameCorrectness

"""Build original-domain prompts for verifiable-reward training on the course base."""
import argparse
import json
from pathlib import Path
import random

from difficulty import sample_questions
from prepare import build_prompt, dataset_file
from refinement import rows


def example(row, root):
    metadata = {k: row[k] for k in ("game_name", "question_id", "question", "options") if k in row}
    metadata["reference_answer"] = row["answer"]
    return {"messages": [{"role": "user", "content": build_prompt(row, "qwen-json")}],
            "images": [str(dataset_file(root, row["image"]))],
            "solution": json.dumps(metadata, ensure_ascii=False)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("data", "pool", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    train = sample_questions(args.data, args.pool)
    rng = random.Random(2071)
    dev = []
    for name in ("sokoban-v1", "maze-train"):
        root = (args.data / name).resolve()
        heldout = [row for row, _ in rows(root, "val.json")]
        for qid in sorted({row["question_id"] for row in heldout}):
            group = [row for row in heldout if row["question_id"] == qid]
            dev.extend((r, root) for r in rng.sample(group, 2))
    for split, items in (("train", train), ("dev", dev)):
        with (args.output / f"{split}.jsonl").open("w") as f:
            for row, root in items:
                print(json.dumps(example(row, root)), file=f)

"""Estimate current-model difficulty on fresh in-domain questions and build matched SFT arms."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import shutil
from tempfile import TemporaryDirectory

from refinement import rows, record
from prepare import build_prompt, dataset_file, load_exclusions
from answers import answer_details

SEED = 20261217
DRAWS = 3


def sample_questions(data, pool):
    rng = random.Random(SEED)
    excluded = load_exclusions()
    groups = defaultdict(list)
    for game, name in (("sokoban", "sokoban-v1"), ("maze", "maze-train")):
        banned = set(excluded)
        for base, annotation in ((data / name, "train.json"), (data / name, "val.json"),
                                 (data / ("fresh-" + game), "data.json")):
            banned.update(key for _, key in rows(base, annotation))
        root = (pool / game).resolve()
        boards = {}
        for row, key in rows(root, "data.json"):
            if row["game_name"] != game:
                raise ValueError("Unexpected game")
            if key in banned or boards.setdefault(key, row["state"]) != row["state"]:
                continue
            groups[game, row["question_id"]].append((row, root))
    samples = []
    if len(groups) != 12:
        raise ValueError("Expected six question types per game")
    for group in sorted(groups):
        samples.extend(rng.sample(groups[group], min(160, len(groups[group]))))
    rng.shuffle(samples)
    return samples


def measure(samples, model, path):
    from swift.infer_engine import InferRequest, RequestConfig, VllmEngine

    engine = VllmEngine(str(model), model_type="qwen2_5_vl", tensor_parallel_size=1,
                        max_model_len=8192, max_num_seqs=48, gpu_memory_utilization=0.9,
                        limit_mm_per_prompt={"image": 1}, seed=SEED)
    with path.open("x") as out:
        for start in range(0, len(samples), 48):
            batch = samples[start:start + 48]
            requests = [InferRequest(messages=[{"role": "user", "content": build_prompt(row, "qwen-json")}],
                                     images=[str(dataset_file(root, row["image"]))],
                                     chat_template_kwargs={"enable_thinking": False}) for row, root in batch]
            counts = [0] * len(batch)
            for draw in range(DRAWS):
                config = RequestConfig(temperature=0.8, top_p=0.95, max_tokens=512,
                                       seed=SEED + draw, stream=False)
                responses = engine.infer(requests, config, use_tqdm=False)
                if len(responses) != len(batch):
                    raise ValueError("Incomplete batch")
                for i, ((row, _), response) in enumerate(zip(batch, responses)):
                    text = response.choices[0].message.content
                    correct = answer_details(dict(row, reference_answer=row["answer"], response=text))["correct"]
                    counts[i] += int(correct)
            for (row, _), count in zip(batch, counts):
                print(json.dumps([row["game_name"], row["data_id"], count]), file=out)
            out.flush()
            print(f"Measured {start + len(batch)} / {len(samples)}", flush=True)


def build(samples, path, validation, output):
    rng = random.Random(SEED)
    scores = {}
    for line in path.read_text().splitlines():
        game, uid, count = json.loads(line)
        if (game, uid) in scores or not 0 <= count <= DRAWS:
            raise ValueError("Invalid difficulty record")
        scores[game, uid] = count
    if len(samples) != len(scores):
        raise ValueError("Measurement is incomplete")
    groups = defaultdict(list)
    for row, root in samples:
        groups[row["game_name"], row["question_id"]].append((row, root))
    arms = {"curated": [], "random": []}
    hist = {}
    for group, group_rows in sorted(groups.items()):
        strata = defaultdict(list)
        for row, root in group_rows:
            strata[scores[row["game_name"], row["data_id"]]].append((row, root))
        mid = strata[1] + strata[2]
        # Include all intermediate examples and a fixed fifth of consistently easy ones.
        chosen = mid + rng.sample(strata[3], len(strata[3]) // 5)
        hist[str(group)] = dict(Counter(scores[r["game_name"], r["data_id"]] for r, _ in group_rows))
        arms["curated"].extend(chosen)
        arms["random"].extend(rng.sample(group_rows, len(chosen)))
    if not arms["curated"]:
        raise ValueError("No usable training examples")
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "datasets"
        stage.mkdir()
        for name, selected in arms.items():
            rng.shuffle(selected)
            folder = stage / name
            folder.mkdir()
            with (folder / "train.jsonl").open("w") as f:
                for row, root in selected:
                    print(json.dumps(record(row, root), ensure_ascii=False), file=f)
            shutil.copyfile(validation, folder / "val.jsonl")
            audit = {"limit_per_game": None, "seed": SEED, "arm": name, "draws": DRAWS,
                     "measured": len(scores), "train_rows": len(selected), "strata": hist}
            (folder / "data-audit.json").write_text(json.dumps(audit, indent=2))
        stage.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("data", "pool", "model", "validation", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    sampled = sample_questions(args.data, args.pool)
    measured = args.pool / "difficulty.jsonl"
    if not measured.exists():
        measure(sampled, args.model, measured)
    build(sampled, measured, args.validation, args.output)

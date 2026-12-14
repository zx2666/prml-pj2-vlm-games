"""Train on game QA and independently generated, non-interactive scatter diagrams."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
import re
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from prepare import build_prompt, dataset_file, load_exclusions
from refinement import rows

COLORS = {"red": "#d93834", "blue": "#3765c4", "green": "#299455", "purple": "#894bab"}
SHAPES = ("circle", "square", "triangle")
SEED = 53521


def example(image, question, answer, evidence=""):
    result = json.dumps({"answer": answer}, ensure_ascii=False)
    return {"images": [str(image)], "messages": [{"role": "user", "content": question},
            {"role": "assistant", "content": (evidence + "\n" if evidence else "") + result}]}


def game_example(root, row, variant):
    image = dataset_file(root, row["image"])
    label = row["answer"]
    question = build_prompt(row, "qwen-json")
    if not variant or not row.get("options"):
        return example(image, question, label)
    if row["game_name"] == "maze":
        index = ord(label) - ord("A")
        if not 0 <= index < len(row["options"]):
            raise ValueError("Invalid option label")
        option = row["options"][index]
        match = re.fullmatch(r"([A-Z])\.\s*(.+)", option)
        if not match or match[1] != label:
            raise ValueError(f"Unaligned letter label: {option}")
        value = match[2]
    else:
        index = int(label) - 1
        if not 0 <= index < len(row["options"]):
            raise ValueError("Invalid option number")
        value = row["options"][index]
    if variant == 1:
        return example(image, question, label, f"The result is {value}.")
    question = row["question"] + '\nReturn the content of the correct option as the value of "answer" in a JSON object.'
    return example(image, "<image>\n" + question, value)


def diagram(folder, index, rng, export_root):
    n = rng.randint(6, 12)
    step, margin = rng.choice((24, 28, 32)), 14
    img = Image.new("RGB", (2*margin+n*step, 2*margin+n*step), rng.choice(("white", "#fffbed", "#f0f5fa")))
    draw = ImageDraw.Draw(img)
    for i in range(n+1):
        pos = margin + step*i
        draw.line((pos, margin, pos, margin+step*n), fill="#b9bec4")
        draw.line((margin, pos, margin+step*n, pos), fill="#b9bec4")
    cells = rng.sample([(r,c) for r in range(n) for c in range(n)], rng.randint(6, 16))
    marks = []
    for r,c in cells:
        color, shape = rng.choice(list(COLORS)), rng.choice(SHAPES)
        marks.append((r,c,color,shape))
        x,y = margin+step*c+step//2, margin+step*r+step//2
        radius = step//3
        box = (x-radius,y-radius,x+radius,y+radius)
        if shape=="circle":
            draw.ellipse(box, fill=COLORS[color])
        elif shape=="square":
            draw.rectangle(box, fill=COLORS[color])
        else:
            draw.polygon([(x,y-radius),(x+radius,y+radius),(x-radius,y+radius)],fill=COLORS[color])
    name = f"scatter-{index:05d}.png"
    img.save(folder/name)
    r,c,color,shape = rng.choice(marks)
    tasks = [
        (f"How many {color} symbols are shown?", sum(m[2]==color for m in marks)),
        (f"How many {shape}s are strictly to the left of column {c}?", sum(m[3]==shape and m[1]<c for m in marks)),
        (f"Which shape is at row {r}, column {c}?", shape),
        (f"What color is at row {r}, column {c}?", color),
        (f"List the column indices of all marks in row {r}, in increasing order.", sorted(m[1] for m in marks if m[0]==r)),
        (f"What is the topmost occupied row for {color} marks?", min(m[0] for m in marks if m[2]==color)),
    ]
    for question, answer in rng.sample(tasks, 3):
        prompt = '<image>\nRead this scatter diagram. Row and column indices start at 0 in the upper left. '+question+' Return a JSON object with an "answer" field.'
        yield example(export_root/name, prompt, answer)


def generate(data, out, final):
    rng = random.Random(SEED)
    forbidden = load_exclusions()
    arms = {"control": [], "transfer": []}
    validation = []
    val_keys = set()
    for game, dirname in (("sokoban","sokoban-v1"),("maze","maze-train")):
        root = (data/dirname).resolve()
        train = list(rows(root,"train.json"))
        dev = list(rows(root,"val.json"))
        training_states = {key for _,key in train}
        heldout = {key for _,key in dev}
        if training_states & heldout or (training_states | heldout) & forbidden:
            raise ValueError(f"State overlap for {game}")
        val_keys.update(heldout)
        groups = defaultdict(list)
        for row,_ in train:
            if row["game_name"] != game:
                raise ValueError("Unexpected game")
            groups[row["question_id"]].append(row)
        if len(groups) != 6:
            raise ValueError(f"Unexpected number of question types in {game}")
        for qid in sorted(groups):
            selected = rng.sample(groups[qid],600)
            for i,row in enumerate(selected):
                arms["control"].append(game_example(root,row,0))
                if i < 400:
                    arms["transfer"].append(game_example(root,row,i%3))
        validation.extend(game_example(root,row,0) for row,_ in dev)
    folder = out/"charts"
    folder.mkdir()
    for i in range(800):
        arms["transfer"].extend(diagram(folder,i,rng,final/"charts"))
    assert len(validation)==1193 and len(arms["control"])==len(arms["transfer"])==7200
    for arm, records in arms.items():
        rng.shuffle(records)
        dest = out/arm
        dest.mkdir()
        for name, items in (("train",records),("val",validation)):
            with (dest/f"{name}.jsonl").open("w",encoding="utf8") as f:
                for item in items:
                    print(json.dumps(item,ensure_ascii=False),file=f)
        audit={"limit_per_game":None,"arm":arm,"train":len(records),"val":len(validation),
               "seed":SEED,"validation_boards":len(val_keys),"official_state_overlap":0,
               "dev_sha256":sha256((dest/"val.jsonl").read_bytes()).hexdigest(),
               "synthetic_scatter_images":800 if arm=="transfer" else 0}
        (dest/"data-audit.json").write_text(json.dumps(audit,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    if args.output.exists():
        parser.error("Use a new directory")
    with TemporaryDirectory(dir=args.output.parent) as tmp:
        stage=Path(tmp)/"data"
        stage.mkdir()
        generate(args.data,stage,args.output.resolve())
        stage.rename(args.output)

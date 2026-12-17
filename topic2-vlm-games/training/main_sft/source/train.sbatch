#!/bin/bash
#SBATCH -p train
#SBATCH --gres=gpu:1
#SBATCH --time=02:00:00
set -euo pipefail
p=$HOME/prml-pj
e=$p/maze-main-sft-01
cd "$p/skills-repo/topic2-vlm-games"
arm=$1
[[ "$arm" == answer || "$arm" == compact ]]
export HF_HUB_OFFLINE=1
export ROLE03_INITIAL_MODEL="$p/maze-path-count-01/candidate/model"
export ROLE03_FREEZE_VIT=true ROLE03_FREEZE_ALIGNER=true ROLE03_LEARNING_RATE=0.00001 ROLE03_EVAL_STEPS=200 MAX_PIXELS=401408
cmp "$e/data/$arm/val.jsonl" "$p/maze-path-count-01/data/val.jsonl"
source "$p/.venv/bin/activate"
bash "$e/train_engine.sh" "$e/data/$arm" full "$e/$arm"
for step in 200 400; do
    checkpoint="$e/$arm/checkpoints/checkpoint-$step"
    model="$e/$arm/model-$step"
    python - "$checkpoint" <<'PY'
import json,sys
from pathlib import Path
from safetensors import safe_open
d=Path(sys.argv[1])
assert json.loads((d/'trainer_state.json').read_text())['global_step']==int(d.name.split('-')[-1])
with safe_open(d/'adapter_model.safetensors',framework='pt') as f:
    assert all('visual.' not in k for k in f.keys())
    assert any(f.get_tensor(k).count_nonzero().item() for k in f.keys() if 'lora_B' in k)
PY
    swift export --model "$ROLE03_INITIAL_MODEL" --model_type qwen2_5_vl --adapters "$checkpoint" --load_args false --merge_lora true --safe_serialization true --torch_dtype bfloat16 --device_map cpu --output_dir "$model" 2>&1 | tee "$e/$arm/export-$step.log"
    test -s "$model/args.json"
    test -s "$model/model.safetensors.index.json"
    (source "$p/.eval-venv/bin/activate"
    python evaluate.py --model "$model" --data-dir "$p/refinement-v1/dev" --games sokoban maze --output-dir "$e" --run-name "dev-$arm-$step")
done

#!/usr/bin/env bash
#SBATCH --job-name=verified-dpo
#SBATCH --gres=gpu:1
set -euo pipefail
p=$HOME/prml-pj
e=$p/verified-preferences
cd "$p/preferences-repo/topic2-vlm-games"
export HF_HUB_OFFLINE=1 WANDB_MODE=disabled MAX_PIXELS=401408
source "$p/.venv/bin/activate"
case "$1" in
smoke|train)
  base="$p/state-skills-v1/new/model"
  interval=50
  steps=-1
  accumulation=4
  prefix=
  if [[ $1 == smoke ]]; then
    base="$p/curriculum-v1/curated/model"
    interval=1
    steps=2
    accumulation=1
    prefix=smoke-
    head -n 8 "$e/data/train.jsonl" > "$e/data/smoke-train.jsonl"
    head -n 8 "$e/data/val.jsonl" > "$e/data/smoke-val.jsonl"
  fi
  run="$e/$1"
  mkdir "$run"
  swift rlhf --rlhf_type dpo --loss_type sigmoid --beta 0.1 --model "$base" --model_type qwen2_5_vl \
    --dataset "$e/data/${prefix}train.jsonl" --val_dataset "$e/data/${prefix}val.jsonl" --split_dataset_ratio 0 \
    --strict true --seed 42 --data_seed 42 --tuner_type lora --target_modules all-linear --lora_rank 16 --lora_alpha 32 \
    --freeze_vit true --freeze_aligner true --torch_dtype bfloat16 --attn_impl sdpa --gradient_checkpointing true \
    --learning_rate 0.000015 --num_train_epochs 1 --max_steps "$steps" --gradient_accumulation_steps "$accumulation" \
    --max_length 4096 --truncation_strategy delete --per_device_train_batch_size 1 --per_device_eval_batch_size 1 \
    --dataloader_num_workers 0 --dataloader_persistent_workers false --logging_steps 10 \
    --save_strategy steps --eval_strategy steps --save_steps "$interval" --eval_steps "$interval" \
    --load_best_model_at_end true --metric_for_best_model eval_loss --greater_is_better false --save_total_limit 2 \
    --report_to none --add_version false --output_dir "$run/checkpoints" 2>&1 | tee "$run/train.log"
  best=$(python - "$run/checkpoints" <<'PY'
import json, sys
from pathlib import Path
states = Path(sys.argv[1]).glob("checkpoint-*/trainer_state.json")
latest = max(states, key=lambda path: int(path.parent.name.split("-")[-1]))
print(json.loads(latest.read_text())["best_model_checkpoint"])
PY
)
  swift export --model "$base" --model_type qwen2_5_vl --adapters "$best" --merge_lora true \
    --load_args false --torch_dtype bfloat16 --device_map cpu --output_dir "$run/model"
  python training/verify_export.py "$best" "$run/model" > "$run/selection.json"
  ;;
dev)
  source "$p/.eval-venv/bin/activate"
  python evaluate.py --model "$e/train/model" --games sokoban maze --data-dir "$p/refinement-v1/dev" --output-dir "$e" --run-name dev-candidate
  python training/select_refinement.py "$e" > "$e/frozen.tmp"
  mv "$e/frozen.tmp" "$e/frozen.json"
  ;;
official)
  source "$p/.eval-venv/bin/activate"
  test -s "$e/frozen.json"
  python evaluate.py --model "$e/train/model" --output-dir "$e" --run-name official-dpo
  ;;
esac

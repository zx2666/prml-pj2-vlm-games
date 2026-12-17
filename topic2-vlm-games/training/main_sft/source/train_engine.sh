#!/usr/bin/env bash
#SBATCH --job-name=prml03-sft
#SBATCH --gres=gpu:1
#SBATCH --time=8:00:00

set -euo pipefail

if [[ $# -lt 3 || $# -gt 4 || ( "$2" != smoke && "$2" != full ) ]]; then
    echo "Usage: sbatch training/role03.sbatch DATA_DIR {smoke|full} RUN_DIR [RESUME_CHECKPOINT]" >&2
    exit 2
fi

data_dir=$(realpath "$1")
run_dir=$(realpath -m "$3")
base=${ROLE03_INITIAL_MODEL:-/shared/models/Qwen2.5-VL-3B-Instruct}
topic=$(pwd -P)
test -f "$topic/training/verify_export.py"
test -f "$base/config.json"
test -f "$data_dir/data-audit.json"
test -s "$data_dir/train.jsonl"
test -s "$data_dir/val.jsonl"

checkpoint_args=()
if [[ $# -eq 4 ]]; then
    resume=$(realpath "$4")
    test -f "$resume/trainer_state.json"
    cmp "$data_dir/data-audit.json" "$(dirname "$(dirname "$resume")")/data-audit.json"
    checkpoint_args=(--resume_from_checkpoint "$resume")
fi

if [[ "$2" == smoke ]]; then
    steps=2
    interval=1
    accumulation=1
else
    steps=-1
    interval=${ROLE03_EVAL_STEPS:-250}
    accumulation=8
fi
python - "$data_dir/data-audit.json" "$2" <<'PY'
import json
import sys
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if (report["limit_per_game"] is not None) != (sys.argv[2] == "smoke"):
    raise SystemExit("Use smoke inputs only for smoke runs, and full inputs for full runs.")
PY

mkdir "$run_dir"
cp "$data_dir/data-audit.json" "$run_dir/"
{ git rev-parse HEAD; nvidia-smi; python -m pip freeze; } > "$run_dir/environment.txt"
export MAX_PIXELS=${MAX_PIXELS:-401408} OMP_NUM_THREADS=4 WANDB_MODE=disabled
swift sft \
    --model "$base" --model_type qwen2_5_vl --check_model false \
    --dataset "$data_dir/train.jsonl" --val_dataset "$data_dir/val.jsonl" \
    --strict true --split_dataset_ratio 0 --seed 42 --data_seed 42 --load_from_cache_file true \
    --tuner_type lora --target_modules all-linear --freeze_vit "${ROLE03_FREEZE_VIT:-true}" --freeze_aligner "${ROLE03_FREEZE_ALIGNER:-true}" \
    --lora_rank 16 --lora_alpha 32 --lora_dropout 0.05 \
    --torch_dtype bfloat16 --attn_impl sdpa --gradient_checkpointing true \
    --learning_rate "${ROLE03_LEARNING_RATE:-0.0001}" --warmup_ratio 0.03 --lr_scheduler_type cosine \
    --per_device_train_batch_size 1 --per_device_eval_batch_size 1 \
    --dataloader_num_workers 0 --dataloader_persistent_workers false \
    --gradient_accumulation_steps "$accumulation" --max_length 4096 \
    --truncation_strategy delete --num_train_epochs 1 --max_steps "$steps" \
    --logging_steps 10 --save_strategy steps --eval_strategy steps \
    --prediction_loss_only true --save_steps "$interval" --eval_steps "$interval" \
    --save_total_limit 2 --load_best_model_at_end false \
    --metric_for_best_model eval_loss --greater_is_better false \
    --add_version false --report_to none \
    --output_dir "$run_dir/checkpoints" "${checkpoint_args[@]}" \
    2>&1 | tee "$run_dir/train.log"


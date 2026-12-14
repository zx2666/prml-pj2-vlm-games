#!/usr/bin/env bash
#SBATCH --gres=gpu:1
set -euo pipefail
p="$HOME/prml-pj"
exp="$p/verified-grpo"
cd "$p/grpo-repo/topic2-vlm-games"
source "$p/.venv/bin/activate"
export HF_HUB_OFFLINE=1 WANDB_MODE=disabled MAX_PIXELS=401408 OMP_NUM_THREADS=4
base=/shared/models/Qwen2.5-VL-3B-Instruct
case "$1" in
train)
 swift rlhf --rlhf_type grpo --model "$base" --model_type qwen2_5_vl --check_model false \
   --dataset "$exp/data/train.jsonl" --val_dataset "$exp/data/dev.jsonl" --split_dataset_ratio 0 \
   --external_plugins training/game_reward.py --reward_funcs game_correctness --use_vllm false \
   --num_generations 4 --num_generations_eval 4 --temperature 0.9 --top_p 0.95 --beta 0.04 \
   --max_completion_length 256 --max_length 4096 --truncation_strategy delete \
   --per_device_train_batch_size 4 --per_device_eval_batch_size 4 --gradient_accumulation_steps 4 \
   --steps_per_generation 4 --tuner_type lora --target_modules all-linear --freeze_vit true --freeze_aligner true \
   --lora_rank 16 --lora_alpha 32 --learning_rate 0.00001 --max_steps 100 --warmup_ratio 0.05 \
   --torch_dtype bfloat16 --attn_impl sdpa --gradient_checkpointing true \
   --dataloader_num_workers 0 --dataloader_persistent_workers false --seed 42 --data_seed 42 \
   --logging_steps 5 --eval_strategy steps --eval_steps 25 --save_strategy steps --save_steps 25 \
   --load_best_model_at_end true --metric_for_best_model reward --greater_is_better true \
   --save_total_limit 2 --add_version false --report_to none --output_dir "$exp/checkpoints"
 best=$(python - "$exp/checkpoints" <<'PY'
import json,sys
from pathlib import Path
p=max(Path(sys.argv[1]).glob("checkpoint-*/trainer_state.json"),key=lambda p:int(p.parent.name.split("-")[-1]))
s=json.loads(p.read_text())
assert s["best_metric"] is not None and Path(s["best_model_checkpoint"]).is_dir()
print(s["best_model_checkpoint"])
PY
)
 swift export --model "$base" --model_type qwen2_5_vl --adapters "$best" --merge_lora true \
   --load_args false --torch_dtype bfloat16 --device_map cpu --output_dir "$exp/model"
 ;;
dev|base-dev|transfer)
 source "$p/.eval-venv/bin/activate"
 case "$1" in
  dev) python evaluate.py --model "$exp/model" --games sokoban maze --data-dir "$p/refinement-v1/dev" --output-dir "$exp" --run-name dev ;;
  base-dev) python evaluate.py --model "$base" --games sokoban maze --data-dir "$p/refinement-v1/dev" --output-dir "$exp" --run-name base-dev ;;
  transfer) python evaluate.py --model "$exp/model" --output-dir "$exp" --run-name frozen-grpo ;;
 esac
 ;;
esac

#!/usr/bin/env bash
set -euo pipefail
p=$HOME/prml-pj
exp=$p/spatial-v1
cd "$p/spatial-repo/topic2-vlm-games"
source "$p/.venv/bin/activate"
export HF_HUB_OFFLINE=1 WANDB_MODE=disabled
case "$1" in
 prepare) python training/spatial_transfer.py "$p/my-data" "$exp/data";;
 train)
 export ROLE03_FREEZE_VIT=false ROLE03_FREEZE_ALIGNER=false ROLE03_LEARNING_RATE=0.00006 ROLE03_EVAL_STEPS=150
 bash training/role03.sbatch "$exp/data/$2" full "$exp/$2" ;;
 dev)
 source "$p/.eval-venv/bin/activate"
 python evaluate.py --model "$exp/$2/model" --data-dir "$p/refinement-v1/dev" --games sokoban maze --output-dir "$exp" --run-name "$3" ;;
 select)
 python training/select_refinement.py "$exp" dev-control > "$exp/frozen.tmp"
 mv "$exp/frozen.tmp" "$exp/frozen.json" ;;
 test)
 source "$p/.eval-venv/bin/activate"
 test -s "$exp/frozen.json"
 python evaluate.py --model "$exp/$2/model" --output-dir "$exp" --run-name "official-$2" ;;
esac

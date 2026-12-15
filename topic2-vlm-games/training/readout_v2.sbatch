#!/usr/bin/env bash
#SBATCH --job-name=readout-v2
#SBATCH --gres=gpu:1
#SBATCH --time=07:00:00

set -euo pipefail
p=$HOME/prml-pj
exp=$p/gridreadout-v2
cd "$p/gridreadout-v2-repo/topic2-vlm-games"

case "$1" in
 prepare)
  source "$p/.venv/bin/activate"
  python training/grid_readout_v2.py "$p/my-data" "$exp/data" --synthetic-val
  python training/grid_readout_v2.py "$p/my-data" "$exp/smoke-data" --limit 8
  ;;
 smoke)
  source "$p/.venv/bin/activate"
  bash training/role03.sbatch "$exp/smoke-data" smoke "$exp/smoke"
  ;;
 train)
  source "$p/.venv/bin/activate"
  export ROLE03_FREEZE_VIT=false ROLE03_FREEZE_ALIGNER=false \
         ROLE03_LEARNING_RATE=0.00006 ROLE03_EVAL_STEPS=150
  bash training/role03.sbatch "$exp/data" full "$exp/full"
  ;;
 dev)
  source "$p/.eval-venv/bin/activate"
  python evaluate.py --model "$exp/full/model" --data-dir "$p/refinement-v1/dev" \
    --games sokoban maze --output-dir "$exp" --run-name dev-candidate
  python evaluate.py --model "$p/gridreadout-v1/full/model" --data-dir "$p/refinement-v1/dev" \
    --games sokoban maze --output-dir "$exp" --run-name dev-v1
  ;;
 select)
  # frozen.json: winner between v2 candidate and V1 (31.0% Snake) by domain-dev accuracy
  python training/select_readout.py "$exp" dev-v1 dev-candidate > "$exp/frozen.tmp"
  mv "$exp/frozen.tmp" "$exp/frozen.json"
  ;;
 test)
  source "$p/.eval-venv/bin/activate"
  test -s "$exp/frozen.json"
  python evaluate.py --model "$exp/full/model" --output-dir "$exp" --run-name official-readout-v2
  ;;
 all)
  bash "$0" prepare
  bash "$0" smoke
  bash "$0" train
  bash "$0" dev
  bash "$0" select
  bash "$0" test
  ;;
 *)
  echo "Usage: sbatch training/readout_v2.sbatch {prepare|smoke|train|dev|select|synthval|test|all}" >&2
  exit 2
  ;;
esac

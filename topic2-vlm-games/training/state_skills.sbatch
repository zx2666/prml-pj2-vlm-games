#!/usr/bin/env bash
#SBATCH --job-name=state-skills
#SBATCH --gres=gpu:1
set -euo pipefail
p=$HOME/prml-pj
e=$p/state-skills-v1
cd "$p/skills-repo/topic2-vlm-games"
export HF_HUB_OFFLINE=1
case "$1" in
train)
  source "$p/.venv/bin/activate"
  export ROLE03_LEARNING_RATE=0.00006 ROLE03_EVAL_STEPS=200
  bash training/role03.sbatch "$e/data/sft" full "$e/new"
  ;;
dev)
  source "$p/.eval-venv/bin/activate"
  python evaluate.py --model "$e/new/model" --games sokoban maze --data-dir "$p/refinement-v1/dev" --output-dir "$e" --run-name dev-candidate
  python training/select_refinement.py "$e" > "$e/frozen.tmp"
  mv "$e/frozen.tmp" "$e/frozen.json"
  ;;
probes)
  source "$p/.eval-venv/bin/activate"
  python evaluate.py --model "$p/curriculum-v1/curated/model" --games sokoban maze --data-dir "$e/data/probes" --output-dir "$e" --run-name probes-original
  python evaluate.py --model "$e/new/model" --games sokoban maze --data-dir "$e/data/probes" --output-dir "$e" --run-name probes-new
  ;;
official)
  test -s "$e/frozen.json"
  source "$p/.eval-venv/bin/activate"
  python evaluate.py --model "$e/new/model" --output-dir "$e" --run-name official-new
  ;;
esac

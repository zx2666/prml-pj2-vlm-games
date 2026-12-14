#!/usr/bin/env bash
set -eu
proj=$HOME/prml-pj
exp=$proj/curriculum-v1
cd "$proj/curriculum-repo/topic2-vlm-games"
export ROLE03_INITIAL_MODEL="$proj/refinement-v1/candidate/model" ROLE03_LEARNING_RATE=0.000015 ROLE03_EVAL_STEPS=25
export HF_HUB_OFFLINE=1 PYTHONHASHSEED=0 MPLBACKEND=Agg
source "$proj/.venv/bin/activate"
case "$1" in
gen)
 python generators/maze_py/gen.py --small 100 --medium 100 --large 100 --seed 20261217 --start-id 20000 --output "$exp/pool/maze"
 python generators/sokoban/main.py --boards 650 --seed 20261217 --output "$exp/pool/sokoban"
 ;;
measure)
 source "$proj/.eval-venv/bin/activate"
 python training/difficulty.py "$proj/my-data" "$exp/pool" "$ROLE03_INITIAL_MODEL" "$proj/refinement-v1/sft/val.jsonl" "$exp/datasets"
 ;;
train)
 bash training/role03.sbatch "$exp/datasets/$2" full "$exp/$2"
 ;;
dev)
 source "$proj/.eval-venv/bin/activate"
 python evaluate.py --model "$exp/$2/model" --output-dir "$exp" --run-name "$3" --games sokoban maze --data-dir "$proj/refinement-v1/dev"
 ;;
final)
 source "$proj/.eval-venv/bin/activate"
 python training/select_refinement.py "$exp" dev-random > "$exp/selection.tmp"
 mv "$exp/selection.tmp" "$exp/selection.json"
 model=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["model"])' "$exp/selection.json")
 if [[ "$model" != "$ROLE03_INITIAL_MODEL" ]]; then
   python evaluate.py --model "$model" --output-dir "$exp" --run-name official-frozen
 fi
 if [[ "$model" != "$exp/curated/model" ]]; then
   python evaluate.py --model "$exp/curated/model" --output-dir "$exp" --run-name curated-transfer --games snake
 fi
 ;;
esac

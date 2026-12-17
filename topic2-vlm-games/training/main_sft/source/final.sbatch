#!/bin/bash
#SBATCH -J main-validate
#SBATCH -p train
#SBATCH --gres=gpu:1
#SBATCH --time=00:45:00
set -euo pipefail
p=$HOME/prml-pj
e=$p/maze-main-sft-01
cd "$p/skills-repo/topic2-vlm-games"
export HF_HUB_OFFLINE=1
source "$p/.eval-venv/bin/activate"
if [[ ! -f "$e/frozen.json" ]]; then python "$e/select_main.py" select; fi
model=$(python -c 'import sys,json; print(json.load(open(sys.argv[1]))["model"] or "")' "$e/frozen.json")
if [[ -z "$model" ]]; then echo 'No qualifying model. Prior releases unchanged.'; exit 0; fi
python evaluate.py --model "$model" --output-dir "$e" --run-name official-main
python "$e/select_main.py" summarize

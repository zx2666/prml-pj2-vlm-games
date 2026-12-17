#!/bin/bash
#SBATCH -J main-audit
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 00:10:00
set -euo pipefail
p=$HOME/prml-pj
e=$p/maze-main-sft-01
cd "$p/skills-repo/topic2-vlm-games"
git rev-parse HEAD > "$e/engine-commit.txt"
export HF_HUB_OFFLINE=1
PYTHONPATH=training:evaluation:"$p/maze-path-count-01" "$p/.venv/bin/python" "$e/prepare_main.py"

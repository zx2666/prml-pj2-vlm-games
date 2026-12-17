#!/usr/bin/env bash
# Use a new sibling of the historical experiment, never its original output directory.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
p="$HOME/prml-pj"
case "${1:---check}" in
    --check|--submit) ;;
    *) echo "Usage: bash reproduce.sh [--check|--submit]" >&2; exit 2 ;;
esac
(cd "$here/source" && sha256sum -c scripts.sha256)
for script in "$here"/source/*.sbatch "$here"/source/*.sh; do bash -n "$script"; done
if python3 -c 'import sys; assert sys.version_info >= (3, 8)' 2>/dev/null; then
    python3 "$here/verify.py"
else
    python "$here/verify.py"
fi
if [[ "${1:---check}" == --check ]]; then exit 0; fi
command -v sbatch >/dev/null
for f in .venv/bin/python .eval-venv/bin/python skills-repo/topic2-vlm-games/evaluate.py \
    balanced-readout-v1/data/balanced/train.jsonl my-data/maze-train/train.json \
    my-data/sokoban-v1/train.json refinement-v1/dev/games_data_test.json \
    maze-path-count-01/candidate/model/config.json maze-path-count-01/dev-candidate/protocol.json \
    maze-path-count-01/data/data-audit.json; do
    [[ -s "$p/$f" ]] || { echo "Missing prerequisite: $f" >&2; exit 1; }
done
e=$(mktemp -d "$p/maze-main-repro-XXXXXXXX")
echo "Run directory: $e"
cp "$here"/source/{*.py,*.sbatch,*.sh,rule.json} "$e/"
cd "$e"
sed -i "s/maze-main-sft-01/${e##*/}/g" *.sbatch rule.json
submit() {
    local name=$1 job
    shift
    job=$(sbatch --parsable -o "$e/$name-%j.log" "$@")
    printf '%s %s\n' "$name" "$job" >> jobs.txt
    printf '%s\n' "${job%%;*}"
}
build=$(submit audit build.sbatch)
a=$(submit answer --dependency="afterok:$build" --kill-on-invalid-dep=yes train.sbatch answer)
b=$(submit compact --dependency="afterok:$build" --kill-on-invalid-dep=yes train.sbatch compact)
submit final --dependency="afterok:$a:$b" --kill-on-invalid-dep=yes final.sbatch
cat jobs.txt

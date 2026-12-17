"""Verify the archived selection and aggregate scores without GPU or test questions."""
import csv
import json
from pathlib import Path
from math import isclose

here = Path(__file__).resolve().parent
results = here / 'results'
data = json.loads((results / 'results.json').read_text(encoding='utf8'))
v = data['validation']
rule = json.loads((here / 'source/rule.json').read_text(encoding='utf8'))
assert v['rule'] == rule

def macro(record, games):
    scores = record['scores']
    assert all(scores[g]['n'] == n for g, n in games.items())
    return sum(scores[g]['correct'] / n for g, n in games.items()) / len(games)

eligible = {}
for name in rule['candidate_order']:
    entry = v['results'][name]
    score = macro(entry, {'sokoban': 653, 'maze': 540})
    assert isclose(score, entry['mean'])
    if score > rule['strict_macro_threshold'] and all(
        not (r['truncated'] or r['missing']) for r in entry['scores'].values()
    ):
        eligible[name] = score
winner = max(eligible, key=eligible.get)
assert winner == v['winner'] == 'compact-400'
official = data['official']
assert v['results'][winner]['model'] == v['model'] == official['model']
games = {'sokoban': 503, 'maze': 504, 'snake': 500}
assert isclose(macro(official,games), official['mean'])
assert isclose(macro(official,{'sokoban':503,'maze':504}), official['domain_mean'])
with (results / 'by_game.csv').open(encoding='utf-8-sig',newline='') as f:
    rows = list(csv.DictReader(f))
assert len(rows)==3 and {r['game_name'] for r in rows}==set(games)
for row in rows:
    r = official['scores'][row['game_name']]
    assert int(row['correct']) == r['correct']
    assert int(row['samples']) == int(row['answer_extracted']) == r['n']
    assert int(row['inference_errors']) == int(row['finish_length']) == 0
print(f"Verified {winner}, domain validation {eligible[winner]:.4%}, official macro {official['mean']:.4%}")

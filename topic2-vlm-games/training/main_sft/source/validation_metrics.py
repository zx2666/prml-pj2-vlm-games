"""Validate the untouched paired dev samples and select only among eligible repairs."""
from pathlib import Path
import json

root=Path(__file__).resolve().parent
def read(f):
    return json.loads(f.read_text(encoding='utf-8'))

def stats(run,games):
    protocol=read(run/'protocol.json')
    done=read(run/'completion.json')
    assert done['status']=='completed' and done['samples']==sum(games.values())
    assert protocol['full_test'] and protocol['temperature']==0 and protocol['max_tokens']==4096
    scores={}
    for game,n in games.items():
        rows=[json.loads(l) for l in (run/f'evaluation/{game}/samples.jsonl').read_text().splitlines()]
        assert len(set(r['uid'] for r in rows))==len(rows)==n and all(r['status']=='ok' for r in rows)
        turns=[r for r in rows if game=='maze' and int(r['question_id'])==4]
        scores[game]=dict(n=n,correct=sum(r['correct'] for r in rows),truncated=sum(r['finish_reason']=='length' for r in rows),
                          missing=sum(not r['answer_extracted'] for r in rows),max_tokens=max(r['completion_tokens'] for r in rows))
        if turns:
            scores[game].update(turns_correct=sum(r['correct'] for r in turns),turns_n=len(turns))
    return dict(model=protocol['model'],scores=scores,mean=sum(v['correct']/v['n'] for v in scores.values())/len(scores))


"""Prepare two equal-size arms from pre-audited training boards only."""
from pathlib import Path
import json, hashlib, shutil, random
from collections import Counter
from prepare import read_split,load_exclusions,dataset_file
from answers import answer_details
from route import Board

E=Path(__file__).resolve().parent
P=E.parent
B=P/'balanced-readout-v1/data/balanced'
seed=120178
def load(f):return json.loads(f.read_text())
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def lines(f):return [json.loads(x) for x in f.read_text().splitlines()]
def build():
    rng=random.Random(seed)
    audit=load(B/'data-audit.json')
    assert audit['official_state_overlap']==0
    parent=load(P/'maze-path-count-01/data/data-audit.json')
    assert digest(B/'train.jsonl')==parent['parent_train_sha256']
    assert digest(B/'val.jsonl')==parent['validation_sha256']
    forbidden=load_exclusions()
    plans={'sokoban':('sokoban-v1',[320,180,360,100,520,120]),'maze':('maze-train',[60,60,100,600,400,60])}
    pairs=[]
    counts=Counter()
    roots=[]
    for game,(folder,plan) in plans.items():
        root=(P/'my-data'/folder).resolve()
        roots.append(root)
        tr,ti,ts,ta=read_split(root,'train',game,forbidden,'answer')
        va,vi,vs,vastats=read_split(root,'val',game,forbidden,'answer')
        assert not ti&vi and not ts&vs
        for key,report in [('train',ta),('val',vastats)]:
            assert report['annotation_sha256']==audit['games'][game][key]['annotation_sha256']
        raw=load(root/'train.json')
        assert len(raw)==len(tr)
        paths={r['state']:r for r in raw if r['question_id']==3}
        for q,n in enumerate(plan,1):
            pool=[i for i,r in enumerate(raw) if r['question_id']==q]
            for i in rng.sample(pool,n):
                r=raw[i]
                original=tr[i]
                trace=''
                if game=='maze' and q==4:
                    state=load(dataset_file(root,r['state']))
                    board=Board(state,paths[r['state']])
                    runs=len(board.runs)
                    assert runs-1==int(r['answer'])
                    trace=f'Turns: {runs} - 1 = {runs-1}.'
                if game=='sokoban' and q==5:
                    state=load(dataset_file(root,r['state']))
                    box,goal=state['boxes'][0],state['targets'][0]
                    dy,dx=(abs(box[k]-goal[k]) for k in ('y','x'))
                    assert dy+dx==int(r['options'][int(r['answer'])-1])
                    trace=f'Distance: {dy} + {dx} = {dy+dx}.'
                target=original['messages'][-1]['content']
                verbose=trace+'\n'+target if trace else target
                assert len(trace)<=42
                for ans in set((target,verbose)):
                    assert answer_details(dict(r,reference_answer=r['answer'],response=ans))['correct'],r['data_id']
                short=dict(original,messages=[original['messages'][0],{'role':'assistant','content':verbose}])
                pairs.append((original,short))
                counts[f'{game}_q{q}']+=1
    # Replay the same generic, previously audited static chart prompts in both arms.
    charts=[r for r in lines(B/'train.jsonl') if not any(Path(r['images'][0]).is_relative_to(rt) for rt in roots)]
    assert len(charts)==792
    for r in rng.sample(charts,320):
        assert Path(r['images'][0]).is_file()
        pairs.append((r,r))
        counts['static_replay']+=1
    assert len(pairs)==3200 and sum(a!=b for a,b in pairs)==1120
    rng.shuffle(pairs)
    assert len(lines(B/'val.jsonl'))==1193
    for idx,arm in enumerate(('answer','compact')):
        d=E/'data'/arm
        d.mkdir(parents=True)
        with (d/'train.jsonl').open('w') as f:
            for items in pairs:print(json.dumps(items[idx],ensure_ascii=False),file=f)
        shutil.copyfile(B/'val.jsonl',d/'val.jsonl')
        report=dict(seed=seed,train=3200,val=1193,game_counts=dict(counts),arm=arm,limit_per_game=None,
            official_state_overlap=0,split_overlap=0,short_explanations=1120*idx,train_hash=digest(d/'train.jsonl'),
            val_hash=digest(d/'val.jsonl'),source_hash=digest(B/'train.jsonl'))
        (d/'data-audit.json').write_text(json.dumps(report,indent=2))
        print(report,flush=True)

if __name__=='__main__':build()

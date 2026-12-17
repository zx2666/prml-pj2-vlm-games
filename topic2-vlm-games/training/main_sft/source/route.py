"""Maze-only path verification and equal-length alternatives."""
import json, random, shutil, hashlib
from itertools import groupby
from collections import deque
from pathlib import Path

DIR={'up':(-1,0),'down':(1,0),'left':(0,-1),'right':(0,1)}

def add(pos,action):
    d=DIR[action]
    return pos[0]+d[0],pos[1]+d[1]

class Board:
    def __init__(self, state, row):
        self.grid=state['maze']
        self.src=tuple(state['playerPosition'])
        self.dst=tuple(state['endPosition'])
        opts=row['options']
        self.path=opts[ord(row['answer'])-65][3:].split(', ')
        assert self.valid(self.path) and self.distance()==len(self.path)
        self.runs=[(a,len(list(g))) for a,g in groupby(self.path)]
        self.trace=', '.join(f'{a} x{n}' for a,n in self.runs)
    def open(self,p):
        i,j=p
        return 0<=i<len(self.grid) and 0<=j<len(self.grid[i]) and self.grid[i][j]!=1
    def valid(self,path):
        p=self.src
        for a in path:
            p=add(p,a)
            if not self.open(p):return False
        return p==self.dst
    def distance(self):
        q=deque([(self.src,0)])
        seen={self.src}
        while q:
            p,n=q.popleft()
            if p==self.dst:return n
            for a in DIR:
                z=add(p,a)
                if self.open(z) and z not in seen:
                    q.append((z,n+1))
                    seen.add(z)
        raise ValueError('Unreachable')
    def matched(self,row,rng):
        # Preserve direction counts when possible. Each wrong path fails simulation.
        n=len(row['options'])
        alternatives=[]
        for i in range(250):
            seq=self.path.copy()
            if i<150:
                if i%2:
                    rng.shuffle(seq)
                else:
                    a,b=rng.sample(range(len(seq)),2)
                    seq[a],seq[b]=seq[b],seq[a]
            else:
                seq[rng.randrange(len(seq))]=rng.choice(list(DIR))
            if seq not in alternatives and not self.valid(seq):
                alternatives.append(seq)
            if len(alternatives)==n-1:break
        idx=ord(row['answer'])-65
        alternatives.insert(idx,self.path)
        assert len(alternatives)==n and sum(self.valid(s) for s in alternatives)==1
        assert len(set(map(len,alternatives)))==1
        options=[chr(65+i)+'. '+', '.join(s) for i,s in enumerate(alternatives)]
        old='\n'.join(row['options'])
        assert row['question'].count(old)==1 and options[idx]==row['options'][idx]
        return dict(row,question=row['question'].replace(old,'\n'.join(options)),options=options,analysis='')

def make_dev(e):
    p=e.parent
    dev=p/'refinement-v1/dev'
    out=e/'matched'
    rng=random.Random(63428)
    rows=[]
    (out/'maze/images').mkdir(parents=True)
    for r in json.loads((dev/'games_data_test.json').read_text()):
        if r['game_name']=='maze' and r['question_id']==3:
            b=Board(json.loads((p/'my-data/maze-train'/r['state']).read_text()),r)
            rows.append(b.matched(r,rng))
            shutil.copyfile(dev/r['image'],out/r['image'])
    assert len(rows)==90
    (out/'games_data_test.json').write_text(json.dumps(rows))
    files={str(x.relative_to(out)):hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(out.rglob('*')) if x.is_file()}
    (out/'manifest.json').write_text(json.dumps({'split':'maze dev matched lengths','files':files}))

if __name__=='__main__':make_dev(Path(__file__).resolve().parent)

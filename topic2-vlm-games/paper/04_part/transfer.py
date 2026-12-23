"""Run offline, after verify04.py. Optionally regenerate the image audit from the course test_data directory."""
from verify04 import R,D,save,require,sha,parse,records
import csv, json, re, sys, zipfile, random, statistics
from collections import Counter
from pathlib import Path
from itertools import product
def read(n):
    with (D/(n+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def numbers(v):return tuple(map(int,re.findall(r'-?\d+',v)))
def decoded(x,key):
    a=numbers(x[key])
    return a if len(a)==(2 if x['qid'] in '01' else 1) else None
def archive():
    return zipfile.ZipFile(next((R/'evidence').glob('*-full.zip')))
def pixels(path,rows,raw,z):
    from PIL import Image
    import numpy as np
    m=(path/'manifest.json').read_bytes().replace(b'\r\n',b'\n')
    require(sha(m)==parse(z,'final/protocol.json')['test_manifest_sha256'],'course manifest')
    files=json.loads(m)['files']
    out=[]
    for x in rows:
        fp=path/x['image']
        require(sha(fp.read_bytes())==files[x['image']],fp)
        im=np.asarray(Image.open(fp).convert('RGB'))
        require(im.shape==(480,480,3),fp)
        # The red cell has a one-pixel border on each side. Read its height
        # to recover the grid size, then sample cells away from the black centre line.
        red=((im==[255,0,0]).all(axis=2))
        step=int(red.any(axis=1).sum())+2
        require(step in [28,42,84],fp)
        size=420//step
        cells=im[30+step//4:450:step,30+step//4:450:step,:]
        def positions(rgb):return np.argwhere((cells==rgb).all(axis=2)).tolist()
        head,food=positions([255,255,0]),positions([255,0,0])
        require(len(head)==len(food)==1,fp)
        length=len(positions([0,0,255]))+1
        out.append(dict(uid=x['uid'],grid=size,head_row=head[0][0],head_col=head[0][1],
                        food_row=food[0][0],food_col=food[0][1],length=length,sha256=files[x['image']]))
    save('grid_metadata',out)
def run(source=None):
    z=archive()
    rows=[r for r in read('pairs') if r['game']=='snake']
    raw=records(z,'final/games/snake.jsonl')
    require(len(rows)==len({x['image'] for x in rows})==500,'coverage')
    if source:pixels(source,rows,raw,z)
    meta={r['uid']:r for r in read('grid_metadata')}
    require(set(meta)==set(raw),'metadata')
    for x in rows:
        uid=x['uid']
        r=raw[uid]
        m=meta[uid]
        x['grid']=n=int(m['grid'])
        require(n=={'Easy':5,'Medium':10,'Hard':15}[r['plot_level']],uid)
        q=int(x['qid'])
        i,j=int(m['head_row']),int(m['head_col'])
        if q<3:
            gt=[(i,j),(int(m['food_row']),int(m['food_col'])),(int(m['length']),)][q]
            require(gt==numbers(x['target']),uid)
        if q==3:
            move=re.search(r'step 1: (\w+)',r['question'])[1]
            di,dj={'up':(-1,0),'down':(1,0),'left':(0,-1),'right':(0,1)}[move]
            x['out']=not (0<=i+di<n and 0<=j+dj<n)
            if x['out']:require(x['target']=='0',uid)
            x['first']=move
        for side in ('left','right'):
            require((decoded(x,side+'_model_answer')==decoded(x,'target'))==(x[side+'_correct']=='True'),uid)
    action=[r for r in rows if r['qid']=='3']
    save('first_step',[dict(uid=r['uid'],grid=r['grid'],row=meta[r['uid']]['head_row'],col=meta[r['uid']]['head_col'],
                            step=r['first'],outside=int(r['out']),target=r['target'],base=r['left_model_answer'],
                            compact=r['right_model_answer']) for r in action])
    print('first-step exits',Counter((r['left_correct'],r['right_correct']) for r in action if r['out']))
    save('action_counts',[dict(actual=i,**{'pred_'+str(j):sum(x['target']==str(i) and x['right_model_answer']==str(j) for x in action) for j in range(4)}) for i in range(4)])
    # Order follows the numerical board ordering in pairs.csv.
    for tag,chosen in [('G',[r for r in rows if r['qid']=='2' and r['transition']=='both_wrong' and
                 abs(int(r['left_model_answer'])-int(r['target']))>abs(int(r['right_model_answer'])-int(r['target']))]),
                       ('H',[r for r in action if r['out'] and r['transition']=='loss'])]:
        x=chosen[0]; uid=x['uid']
        dest=D/'cases'
        if source:(dest/(tag+'.png')).write_bytes((source/x['image']).read_bytes())
        require(sha((dest/(tag+'.png')).read_bytes())==meta[uid]['sha256'],tag)
        obj=dict(selection=dict(slot=tag,candidates=len(chosen),**x))
        for side,model in [('left','base'),('right','final')]:
            obj[side+'_raw']=records(z,model+'/games/snake.jsonl')[uid]
            obj[side+'_score']=records(z,model+'/evaluation/snake/samples.jsonl')[uid]
        (dest/(tag+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
        print(tag,uid,len(chosen))
    reasons=[
        '碰墙后的终点可逐步复核，检验从错误选项到正确选项的变化。',
        '给出一条达到距离下界的路线，检验固定回答不可达。',
        '行号改对且列号保持，观察定位纠正。',
        '行号保持但列号改错，核查旧答案的额外括号是否影响判分。',
        '同图分开问路线和转弯次数，区分段数错误与减法错误。',
        '基座截断，定版给出正确选项，区分恢复输出与状态判断。',
        '两版均错误但绝对误差变小，对照最常见的蛇长预测。',
        '第一步就出界且由对变错，无须推演剩余动作即可核查。']
    candidates={x['slot']:x['candidates'] for x in read('selection')}
    original={x['slot']:x for x in read('cases')}
    index=[]
    for tag,reason in zip('ABCDEFGH',reasons):
        if tag in original: x=original[tag]
        else: x=json.loads((D/'cases'/(tag+'.json')).read_text('utf8'))['selection']
        index.append(dict(case=tag,uid=x['uid'],task=x['task'],candidates=candidates.get(tag,x.get('candidates')),
                          base=x['left_model_answer'],compact=x['right_model_answer'],target=x['target'],
                          transition=x['transition'],reason=reason,picture='cases/'+tag+'.png'))
    save('case_index',index)
    groups=[]
    for qset in ['0','1','2','3','4','01','234','01234']:
        group=[x for x in rows if x['qid'] in qset]
        for grid in (0,5,10,15):
            v=[x for x in group if not grid or x['grid']==grid]
            transitions=Counter(x['transition'] for x in v)
            net=transitions['gain']-transitions['loss']
            groups.append(dict(tasks=qset,grid=grid,n=len(v),base=sum(x['left_correct']=='True' for x in v),
                compact=sum(x['right_correct']=='True' for x in v),gain=transitions['gain'],loss=transitions['loss'],
                delta=100*net/len(v)))
    save('by_size',groups)
    results=[]
    for q in '01234':
        subset=[r for r in rows if r['qid']==q]
        for m,key in [('Base','left_model_answer'),('Compact-400','right_model_answer')]:
            observed=sum(decoded(x,key)==decoded(x,'target') for x in subset)
            expected=mae=0
            for n in (5,10,15):
                b=[x for x in subset if x['grid']==n]
                expected+=sum(decoded(i,key)==decoded(j,'target') for i,j in product(b,b))/len(b)
                if q=='2':mae+=sum(abs(int(i[key])-int(j['target'])) for i,j in product(b,b))/len(b)
            results.append(dict(qid=q,task=subset[0]['task'],model=m,n=len(subset),hits=observed,
                 shuffled_hits=expected,mae=statistics.mean(abs(int(x[key])-int(x['target'])) for x in subset) if q=='2' else '',
                 shuffled_mae=mae/len(subset) if q=='2' else ''))
    save('shuffle',results)
    # Stratify by task, retaining all 100 items per task. Snake has one item per image.
    rng=random.Random(42)
    draws=[]
    diffs=[[int(x['right_correct']=='True')-int(x['left_correct']=='True') for x in rows if x['qid']==q] for q in '01234']
    for _ in range(10000):
        d=[sum(rng.choices(b,k=len(b))) for b in diffs]
        loc=sum(d[:2])/2;oth=sum(d[2:])/3
        draws.append((loc,oth,loc-oth))
    ci=[]
    for key,v in zip(('localization','remaining','difference'),zip(*draws)):
        a=statistics.quantiles(v,n=40,method='inclusive')
        ci.append(dict(group=key,draws=10000,seed=42,lower=a[0],upper=a[-1]))
    save('contrast_ci',ci)
    print(ci)
    print('coordinate misses',Counter((a==c,b==d) for x in rows if x['qid'] in '01'
            for a,b in [numbers(x['target'])] for c,d in [numbers(x['right_model_answer'])]))
    print('OK')
if __name__=='__main__':run(Path(sys.argv[1]) if len(sys.argv)>1 else None)

"""Audit the archived course run and regenerate the diagnostic data. Python 3.10+."""
from pathlib import Path
import csv, hashlib, io, json, re, statistics, zipfile, random
from collections import Counter, defaultdict
R=Path(__file__).resolve().parent
D=R/'data'
D.mkdir(exist_ok=True)
def save(name, rows):
    with (D/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def require(v,msg):
    if not v: raise ValueError(msg)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def parse(z,name):
    return json.loads(z.read(name))
def records(z,name):
    rows=[json.loads(r) for r in z.read(name).splitlines()]
    result={r['uid']:r for r in rows}
    require(len(result)==len(rows),name)
    return result
def coords(value):
    return tuple(map(int,re.findall(r'-?\d+',str(value))))
def main():
    source=next((R/'evidence').glob('*-full.zip'))
    z=zipfile.ZipFile(source)
    sums={n:h for h,n in (s.split('  ',1) for s in z.read('SHA256SUMS.txt').decode().splitlines())}
    require(set(sums)==set(z.namelist())-{'SHA256SUMS.txt'},'manifest coverage')
    for n,h in sums.items(): require(sha(z.read(n))==h,n)
    print('Verified files:',len(sums),'archive:',sha(source.read_bytes()))
    out=next(n[:-len('pairs.csv')] for n in z.namelist() if n.endswith('/pairs.csv'))
    for k in ['pairs','cases','selection','scores','changes','tasks','numeric','bootstrap','extraction','reachability']:
        (D/(k+'.csv')).write_bytes(z.read(out+k+'.csv'))
    def read(k):
        return list(csv.DictReader(io.StringIO((D/(k+'.csv')).read_text('utf-8-sig'))))
    (D/'cases').mkdir(exist_ok=True)
    for k in 'ABCDEF':
        for ext in ['png','json']:
            path='cases/'+k+'.'+ext
            (D/path).write_bytes(z.read(out+path))
    raw,score={},{}
    for model in ('base','final'):
        pr=parse(z,model+'/protocol.json')
        samp=parse(z,model+'/effective-sampling.json')
        require((samp['temperature'],samp['sampling_type'],samp['seed'],samp['max_tokens'])==(0,'GREEDY',0,4096),'sampling')
        done=parse(z,model+'/completion.json')
        require(done['full_test'] and done['samples']==1507 and done['status']=='completed',model)
        if model=='base': base=pr
        else:
            for key in ('games','version','test_manifest_sha256','evaluator_files','temperature','max_tokens','resources'):
                require(base[key]==pr[key],key)
            require(base['model_files']!=pr['model_files'],'weights')
        for name,h in done['evaluation_hashes'].items():
            require(sums[model+'/'+name]==h,name)
        raw[model],score[model]={},{}
        for g,n in [('sokoban',503),('maze',504),('snake',500)]:
            sourcepath=model+'/games/'+g+'.jsonl'
            require(sums[sourcepath]==done['input_hashes'][g],g)
            a=records(z,sourcepath)
            b=records(z,model+'/evaluation/'+g+'/samples.jsonl')
            require(a.keys()==b.keys() and len(a)==n,g)
            raw[model].update(a)
            score[model].update(b)
        require(len(raw[model])==1507,model)
    pairs=read('pairs')
    require(len(pairs)==len({r['uid'] for r in pairs})==1507,'pair IDs')
    turns,loc,groups={},[],defaultdict(list)
    for x in pairs:
        u=x['uid']
        a,b=[raw[m][u] for m in ('base','final')]
        for key in ('question','image','reference_answer','prompt','options','data_id','question_id'):
            require(a[key]==b[key],u)
        for m,side in [('base','left'),('final','right')]:
            s=score[m][u]
            require(s['status']=='ok' and str(s['correct'])==x[side+'_correct'] and
                    str(s['reference_answer'])==x['target'] and
                    str(s['model_answer'] if s['answer_extracted'] else '')==x[side+'_model_answer'],u)
        c,d=[int(score[m][u]['correct']) for m in ('base','final')]
        require(x['transition']==['both_wrong','gain','loss','both_right'][2*c+d],u)
        g,q=b['game_name'],b['question_id']
        groups[g].append((x['image'],c,d))
        if g=='maze' and q in [3,4]:
            t=turns.setdefault(b['image'],dict(image=b['image']))
            if q==3:
                opts=[re.findall(r'\b(?:up|down|left|right)\b',opt.lower()) for opt in b['options']]
                j=ord(b['reference_answer'])-65
                ls=list(map(len,opts))
                seq=opts[j]
                require(len(ls)==5 and ls.count(min(ls))==1 and ls[j]==min(ls) and ls.count(min(ls)+1)==4,u)
                t.update(path_uid=u,option_lengths=' '.join(map(str,ls)),shortest=chr(65+ls.index(min(ls))),
                         chosen=score['final'][u]['model_answer'],reference=b['reference_answer'],
                         changes=sum(x!=y for x,y in zip(seq,seq[1:])),path_ok=d)
            else:
                mat=re.fullmatch(r'Turns: (\d+) - 1 = (\d+)\.\s*\{"answer": "(\d+)"\}',b['response'].strip())
                require(mat,u)
                seg,val,ans=map(int,mat.groups())
                t.update(turn_uid=u,truth=int(x['target']),base=int(x['left_model_answer']),segments=seg,
                         final=ans,arithmetic_ok=int(seg-1==val==ans),turn_ok=d)
        if g=='snake' and q in [0,1]:
            l,r,ref=[coords(x[key]) for key in ('left_model_answer','right_model_answer','target')]
            loc.append(dict(uid=u,task=x['task'],base_pair=l,final_pair=r,target=ref,
                     base_ok=c,final_ok=d,base_numeric=int(l==ref),final_numeric=int(r==ref)))
    for key,t in turns.items():
        require(t['changes']==t['truth'] and t['arithmetic_ok'] and t['path_ok'],key)
    require(len(turns)==84 and sum(t['turn_ok'] for t in turns.values())==10,'turn counts')
    save('maze_check',list(turns.values()))
    save('coordinate_check',loc)
    print('Coordinate matches including punctuation variants:',[sum(x[k] for x in loc) for k in ['base_ok','final_ok','base_numeric','final_numeric']])
    for g,rows in groups.items():
        blocks=defaultdict(list)
        for key,c,d in rows: blocks[key].append(d-c)
        rng=random.Random(42)
        b=[(sum(v),len(v)) for v in blocks.values()]
        vals=[]
        for _ in range(2000):
            delta,n=zip(*rng.choices(b,k=len(b)))
            vals.append(100*sum(delta)/sum(n))
        quant=statistics.quantiles(vals,n=40,method='inclusive')
        ci=next(x for x in read('bootstrap') if x['game']==g)
        require([round(quant[i],4) for i in (0,-1)]==[float(ci[k]) for k in ('low_pp','high_pp')],g)
        print(g,len(blocks),Counter((c,d) for _,c,d in rows),ci['low_pp'],ci['high_pp'])
    for i in read('cases'):
        item=parse(z,out+'cases/'+i['slot']+'.json')
        for tag,m in [('left','base'),('right','final')]:
            require(item[tag+'_raw']==raw[m][i['uid']] and item[tag+'_score']==score[m][i['uid']],i['slot'])
    paths=[x for x in pairs if x['game']=='snake' and x['qid']=='4']
    require(len(paths)==100 and sum(x['target']=='-1' for x in paths)==13 and
            all(x['left_model_answer']==x['right_model_answer']=='-1' for x in paths),'path')
    v=json.loads((D/'validation.json').read_text('utf8'))
    series=[]
    for branch in ('answer','compact'):
        for step in (0,200,400):
            rec=v['parent'] if not step else v['results'][branch+'-'+str(step)]
            sk,mz=[rec['scores'][k] for k in ('sokoban','maze')]
            mean=50*(sk['correct']/sk['n']+mz['correct']/mz['n'])
            require(abs(mean-100*rec['mean'])<1e-6,branch)
            series.append(dict(branch=branch,step=step,mean=mean,turns=mz['turns_correct']))
    save('trajectory',series)
    print('Verified all paired answers, maze checks, cases and validation totals.')
if __name__=='__main__': main()

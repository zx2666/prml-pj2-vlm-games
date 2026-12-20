"""Optional data refresh: python prepare.py ROOT_OF_G36_CHECKOUT. Uses local archives only."""
import io, csv, sys, zipfile, json
from pathlib import Path
from PIL import Image
R=Path(__file__).resolve().parent
D=R/'data'
D.mkdir(exist_ok=True)
repo=Path(sys.argv[1])
w=repo/'04_work'
topic=repo/'topic2-vlm-games'
with zipfile.ZipFile(w/'iclr2025.zip') as z:
 for name in ('iclr2025_conference.sty','iclr2025_conference.bst','natbib.sty','fancyhdr.sty'):
  (R/name).write_bytes(z.read('ICLR 2025 Template/'+name))
def export(n,t):
 with (D/(n+'.csv')).open('w',encoding='utf8',newline='') as h:
  a=csv.DictWriter(h,fieldnames=list(t[0]))
  a.writeheader(); a.writerows(t)
for n in ('results.json','by_game.csv','summary.csv'):
 (D/n).write_bytes((topic/'training/main_sft/results'/n).read_bytes())
with zipfile.ZipFile(w/'paper-18520-9960.zip') as z:
 def read(n):return list(csv.DictReader(io.StringIO(z.read('paper-18520-9960/'+n+'.csv').decode('utf-8-sig'))))
 for n in ['scores','paired','bootstrap','snake_tasks','diagnostics']:export(n,read(n))
 items=read('items')
questions=json.loads((topic/'test_data/games_data_test.json').read_text(encoding='utf8'))
maze=[x for x in questions if x['game_name']=='maze']
assert len(maze)==504 and all(bool(q.get('options'))==(q['question_id']!=4) for q in maze)
export('maze_format',[dict(question_id=i,free=sum(not q.get('options') for q in maze if q['question_id']==i),choice=sum(bool(q.get('options')) for q in maze if q['question_id']==i)) for i in range(1,7)])
a,b=[{x['data_id']:x for x in items if x['game']=='snake' and x['model']==m} for m in ['baseline','balanced']]
assert set(a)==set(b) and len(a)==500
pairs=[]
for k in sorted(a,key=lambda s:int(s.split('-')[1])):
 u,v=a[k],b[k]
 assert u['reference_answer']==v['reference_answer'] and u['uid']==v['uid']
 pairs.append(dict(id=k,q=int(u['question_id']),ref=u['reference_answer'],base=u['model_answer'],balanced=v['model_answer'],l=int(u['correct']=='True'),r=int(v['correct']=='True')))
export('snake_pairs',pairs)
cases=[]
for q,ok in [(1,(0,1)),(0,(1,0)),(2,(0,0)),(4,(0,0))]:
 for x in pairs:
  if x['q']!=q or (x['l'],x['r'])!=ok:continue
  if q==2 and abs(int(x['base'])-int(x['ref']))<=abs(int(x['balanced'])-int(x['ref'])):continue
  if q==4 and int(x['ref'])==-1:continue
  cases.append(x)
  item=next(j for j in questions if j['data_id']==x['id'])
  im=Image.open(topic/'test_data'/item['image']).convert('RGB')
  im.thumbnail((740,740));im.save(D/(x['id']+'.png'))
  break
export('cases',cases)
print(cases)
print([(k,sum(int(x['ref'])==k for x in pairs if x['q']==2)) for k in [5,10]])

"""Run with Python 3.10+, numpy, matplotlib>=3.6 and Pillow. No model or network required."""
from pathlib import Path
import csv,json
import numpy as np
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
R=Path(__file__).resolve().parent
D=R/'data'; F=R/'figures'; F.mkdir(exist_ok=True)
def read(n):
 with (D/(n+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(n,rows):
 with (D/(n+'.csv')).open('w',newline='',encoding='utf8') as f:csv.writer(f).writerows(rows)
J=json.loads((D/'results.json').read_text(encoding='utf8'))
V=J['validation']; S=J['official']['scores']
assert V['winner']=='compact-400'
B='#225B89'; O='#AB4A24'; G='#87939D'; K='#202325'
mpl.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','DejaVu Serif'],'font.size':9.5,'axes.titlesize':10,'axes.labelsize':9.3,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.7,'text.color':K,'axes.axisbelow':True,'xtick.major.size':2.5,'ytick.major.size':2.5,'legend.frameon':False,'legend.fontsize':8.9,'pdf.fonttype':42,'hatch.linewidth':.5})
def pair(title1,title2,h=2.05,w=.43):
 fig,axs=plt.subplots(1,2,figsize=(6.6,h))
 fig.subplots_adjust(wspace=w)
 for a,t in zip(axs,[title1,title2]):
  a.set_title(t,loc='left',weight='bold',pad=8)
  a.grid(axis='y',color='#DFE2E4',lw=.5)
 return (fig,*axs)
def save(fig,n):
 for ext in ['pdf','png']:fig.savefig(F/(n+'.'+ext),bbox_inches='tight',pad_inches=.045,dpi=360)
 plt.close(fig)
def bars(a,labels,vs,names,ylim,fmt='.1f'):
 x=np.arange(len(labels))
 for j,(v,name) in enumerate(zip(vs,names)):
  p=a.bar(x+(j-.5)*.37,v,width=.34,color=[G,B][j],label=name)
  a.bar_label(p,labels=[format(i,fmt) for i in v],padding=2,fontsize=8.2)
 a.set_xticks(x,labels);a.set_ylim(0,ylim)
 a.legend(loc='upper center',bbox_to_anchor=(.5,-.15),ncol=2,columnspacing=1.15,handlelength=1.2)
scores=read('scores')
games=['sokoban','maze','snake']
def counts(m):return [int(next(z['correct'] for z in scores if z['model']==m and z['game']==g)) for g in games]
base=counts('baseline')
final=[S[g]['correct'] for g in games]
assert final==[375,402,168] and sum(base)==344
ns=np.array([S[g]['n'] for g in games])
fig,a,b=pair('(a)  Test accuracy','(b)  Maze composition',w=.44)
bars(a,['Sokoban','Maze','Snake'],100*np.array([base,final])/ns,['Base','Compact-400'],100)
a.set_ylabel('Accuracy (%)')
m=S['maze'];turns=m['turns_n'];wrong=turns-m['turns_correct']
mat=np.array([[turns,m['n']-turns],[wrong,m['n']-m['correct']-wrong]])
low=np.zeros(2)
for j,lab in enumerate(['Turns','Other']):
 val=100*mat[:,j]/mat.sum(1)
 b.bar([0,1],val,.56,bottom=low,color=[O,'#DFE4E8'][j],label=lab)
 for i in range(2):b.text(i,low[i]+val[i]/2,f'{mat[i,j]} ({val[i]:.1f}%)',va='center',ha='center',color='white' if not j else K,fontsize=8.6)
 low+=val
b.set(ylim=(0,100),ylabel='Share (%)',xticks=[0,1],xticklabels=['All questions','Final errors'])
b.legend(ncol=2,loc='upper center',bbox_to_anchor=(.5,-.15),handlelength=1.2)
save(fig,'performance')
fig,a,b=pair('(a)  In-domain validation','(b)  Maze turn counting')
rows=[['branch','step','ID_pct','sokoban','maze_other','turns','truncated']]
for j,arm in enumerate(['answer','compact']):
 series=[V['parent']]+[V['results'][f'{arm}-{n}'] for n in (200,400)]
 for step,v in zip([0,200,400],series):
  z=v['scores']['maze'];rows.append([arm,step,v['mean']*100,v['scores']['sokoban']['correct'],z['correct']-z['turns_correct'],z['turns_correct'],z['truncated']])
 for ax,ys in [(a,[v['mean']*100 for v in series]),(b,[v['scores']['maze']['turns_correct'] for v in series])]:
  ax.plot([0,200,400],ys,['o--','s-'][j],mfc=['white',B][j],color=[O,B][j],label=arm.title(),ms=4.7,lw=1.3)
  ax.set(xticks=[0,200,400],xlim=(-20,425),xlabel='Continuation steps')
a.axhline(V['rule']['strict_macro_threshold']*100,color=K,lw=.9,ls=':',label='Selection cutoff')
a.set(ylabel='ID mean (%)',ylim=(75.7,76.8),yticks=[75.8,76,76.2,76.4,76.6,76.8])
b.set(ylabel='Correct answers (of 90)',yticks=[8,10,12,14,16,18],ylim=(8,19))
fig.legend(*a.get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,-.12),ncol=3)
write('trajectory',rows);save(fig,'trajectory')
pairs=read('snake_pairs');assert len(pairs)==len(set(x['id'] for x in pairs))==500
tasks=['Head','Food','Length','Action','Path']
groups=[[x for x in pairs if int(x['q'])==i] for i in range(5)]
lr=np.array([[[int(x['l']),int(x['r'])] for x in g] for g in groups])
assert lr.shape==(5,100,2)
delta=lr[:,:,1]-lr[:,:,0];gain=(delta==1).sum(1);loss=(delta==-1).sum(1)
assert (sum(gain),sum(loss))==(98,8)
assert all(x['base']==x['balanced']=='-1' for x in groups[4])
write('changes',[['task','Base','Balanced','corrected','lost'],*zip(tasks,*lr.sum(1).T,gain,loss)])
fig,a,b=pair('(a)  Historical Snake accuracy','(b)  Changes on paired questions',2.2,.49)
bars(a,tasks,lr.sum(1).T,['Base','Balanced'],60,'.0f')
a.tick_params(axis='x',labelsize=8.4);a.set_ylabel('Accuracy (%)')
y=np.arange(4,-1,-1);b.grid(False);b.grid(axis='x',color='#DFE2E4',lw=.5)
b.barh(y,-loss,.49,color=O,label='Lost');b.barh(y,gain,.49,color=B,label='Corrected')
b.set(yticks=y,yticklabels=tasks,xlim=(-12,54),xticks=[-10,0,10,20,30,40,50])
b.axvline(0,color=K,lw=.65)
for i,p in enumerate(y):
 if loss[i]:b.text(-loss[i]-1,p,str(-loss[i]),ha='right',va='center',fontsize=8.4)
 b.text(gain[i]+1,p,str(gain[i]),va='center',fontsize=8.4)
b.legend(ncol=2,loc='upper center',bbox_to_anchor=(.5,-.15),handlelength=1.2)
save(fig,'paired')
fig,a,b=pair('(a)  Predicted lengths','(b)  Absolute error by true length',2.1,.44)
ref,basep,bal=[np.array([int(x[k]) for x in groups[2]]) for k in ['ref','base','balanced']]
report=[['model','MAE','permutation_MAE','correct','permutation_correct']]
bins=np.arange(4,21)
for j,(lab,x,col) in enumerate([('Base',basep,G),('Balanced',bal,B),('Target',ref,O)]):
 freq=np.array([(x==i).sum() for i in bins])
 a.bar(bins+(j-1)*.30,freq,width=.30,color=col,label=lab)
 if j==2:continue
 report.append([lab,np.abs(x-ref).mean(),np.abs(x[:,None]-ref).mean(),sum(x==ref),(x[:,None]==ref).sum()/len(ref)])
 levels=np.unique(ref)
 b.plot(levels,[np.abs(x[ref==k]-k).mean() for k in levels],['o--','s-'][j],lw=1.2,ms=3.8,color=col,label=lab)
a.set(xticks=bins[::2],xlabel='Length (cells)',ylabel='Frequency',ylim=(0,80))
b.set(xticks=np.arange(10,21,2),xlabel='True length (cells)',ylabel='Mean absolute error (cells)',ylim=(0,17))
a.legend(loc='upper right',handlelength=1)
b.legend(loc='upper left')
write('permutation',report);save(fig,'length')
fig,a,b=pair('(a)  Snake answer extraction','(b)  Accuracy on all Snake items',2,.43)
hist=read('snake_tasks')
for j,m in enumerate(['reasoning','answer-only']):
 t=[next(z for z in hist if z['task']==k and z['model']==m) for k in tasks]
 for ax,key in [(a,'missing'),(b,'correct')]:
  ax.bar(np.arange(5)+(j-.5)*.36,[int(z[key]) for z in t],.335,label=['Reasoning','Answer-only'][j],color=[G,B][j])
  ax.set_xticks(np.arange(5),tasks,fontsize=8.2)
a.set(ylabel='Missing answers (of 100)',ylim=(0,100));b.set(ylabel='Accuracy (%)',ylim=(0,55))
fig.legend(*a.get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,-.03),ncol=2)
save(fig,'supervision')
cases=read('cases')
fig,axs=plt.subplots(1,4,figsize=(6.75,1.9))
fig.subplots_adjust(wspace=.13)
for ax,c,lab in zip(axs,cases,['(a) Food, 3','(b) Head, 130','(c) Length, 22','(d) Path, 9']):
 with Image.open(D/(c['id']+'.png')) as im:ax.imshow(np.array(im),interpolation='none')
 ax.set_axis_off();ax.set_title(lab,fontsize=9.2)
save(fig,'boards')
print(report)

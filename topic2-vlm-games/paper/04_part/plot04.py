"""Rebuild paper figures from verified data, with eight original test images."""
from pathlib import Path
import csv
import numpy as np
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator
R=Path(__file__).resolve().parent
D=R/'data'
F=R/'figures'
F.mkdir(exist_ok=True)
def read(k):
    with (D/(k+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
B='#195887'; O='#B04D23'; G='#778693'; K='#1A2228'; L='#DBE0E4'
mpl.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','DejaVu Serif'],
 'font.size':10,'axes.titlesize':10.6,'axes.titleweight':'bold','axes.spines.top':False,
 'axes.spines.right':False,'axes.linewidth':.65,'text.color':K,'axes.axisbelow':True,
 'xtick.major.size':2.5,'ytick.major.size':2.5,'legend.frameon':False,
 'legend.fontsize':9.5,'pdf.fonttype':42,'hatch.linewidth':.45})
def save(fig,name):
    for ext in ['pdf','png']:
        fig.savefig(F/(name+'.'+ext),dpi=360,bbox_inches='tight',pad_inches=.055)
    plt.close(fig)
def twin(t1,t2,h=1.65,w=.38):
    f,a=plt.subplots(1,2,figsize=(6.8,h))
    f.subplots_adjust(wspace=w)
    for ax,t in zip(a,[t1,t2]):
        ax.set_title(t,loc='left',pad=6)
        ax.grid(axis='y',lw=.55,color=L)
    return f,*a
t=read('trajectory')
f,a,b=twin('(a)  ID validation mean (%)','(b)  Maze turns correct (of 90)',1.35,.27)
for k,mark,col,ls in [('answer','o',O,'--'),('compact','s',B,'-')]:
    rows=[r for r in t if r['branch']==k]
    for ax,key in [(a,'mean'),(b,'turns')]:
        ax.plot([int(r['step']) for r in rows],[float(r[key]) for r in rows],marker=mark,
                mfc='white' if k=='answer' else col,color=col,ls=ls,label=k.title(),ms=4.8,lw=1.35)
        ax.set(xticks=[0,200,400],xlim=(-24,424),xlabel='Continuation steps')
a.axhline(76.60,color=K,ls=':',lw=.9,label='Selection threshold')
a.set(ylim=(75.69,76.79),yticks=[75.8,76,76.2,76.4,76.6])
b.set(ylim=(8,19),yticks=[8,10,12,14,16,18])
f.legend(*a.get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.51,-.21),ncol=3)
save(f,'trajectory')
tasks=read('tasks')
snake=[r for r in tasks if r['game']=='snake']

def pair(t1,t2,h=1.85,w=.4):
    return twin(t1,t2,h,w)
def bars(a,labels,vs,names,ylim,fmt='.1f'):
 x=np.arange(len(labels))
 for j,(v,name) in enumerate(zip(vs,names)):
  p=a.bar(x+(j-.5)*.37,v,width=.34,color=[G,B][j],label=name)
  a.bar_label(p,labels=[format(i,fmt) for i in v],padding=2,fontsize=8.2)
 a.set_xticks(x,labels);a.set_ylim(0,ylim)
 a.legend(loc='upper center',bbox_to_anchor=(.5,-.15),ncol=2,columnspacing=1.15,handlelength=1.2)

games=['Sokoban','Maze','Snake']
changes=read('changes')[:3]
base,final,ns=[np.array([int(r[k]) for r in changes]) for k in ('left','right','n')]
S={'maze':dict(turns_n=84,turns_correct=int(tasks[9]['right']),n=int(ns[1]),correct=int(final[1]))}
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

tasks=['Head','Food','Length','Action','Path']
lr=np.array([[[int(x['left']),int(x['right'])]] for x in snake])
gain,loss=[np.array([int(x[k]) for x in snake]) for k in ('gain','loss')]
fig,a,b=pair('(a)  Snake accuracy (%)','(b)  Changes on paired questions',1.77,.37)
bars(a,tasks,lr.sum(1).T,['Base','Compact-400'],72,'.0f')
a.tick_params(axis='x',labelsize=8.4);a.set_ylabel('')
y=np.arange(4,-1,-1);b.grid(False);b.grid(axis='x',color='#DFE2E4',lw=.5)
b.barh(y,-loss,.49,color=O,label='Lost');b.barh(y,gain,.49,color=B,label='Corrected')
b.set(yticks=y,yticklabels=tasks,xlim=(-15,64),xticks=[-10,0,10,20,30,40,50,60])
b.axvline(0,color=K,lw=.65)
for i,p in enumerate(y):
 if loss[i]:b.text(-loss[i]-1,p,str(-loss[i]),ha='right',va='center',fontsize=8.4)
 b.text(gain[i]+1,p,str(gain[i]),va='center',fontsize=8.4)
b.legend(ncol=2,loc='upper center',bbox_to_anchor=(.5,-.15),handlelength=1.2)
save(fig,'paired')
fig,a,b=pair('(a)  Predicted lengths','(b)  Absolute error by true length',2.1,.44)

ref,basep,bal=[np.array([int(x[k]) for x in read('pairs') if x['game']=='snake' and x['qid']=='2']) for k in ['target','left_model_answer','right_model_answer']]
bins=np.arange(min(basep.min(),bal.min(),ref.min()),max(basep.max(),bal.max(),ref.max())+1)
for j,(lab,x,col) in enumerate([('Base',basep,G),('Compact-400',bal,B),('Target',ref,O)]):
 freq=np.array([(x==i).sum() for i in bins])
 a.bar(bins+(j-1)*.30,freq,width=.30,color=col,label=lab)
 if j==2:continue

 levels=np.unique(ref)
 b.plot(levels,[np.abs(x[ref==k]-k).mean() for k in levels],['o--','s-'][j],lw=1.2,ms=3.8,color=col,label=lab)
a.set(xticks=bins[::2],xlabel='Length (cells)',ylabel='Frequency',ylim=(0,80))
b.set(xticks=np.arange(10,21,2),xlabel='True length (cells)',ylabel='Mean absolute error (cells)',ylim=(0,17))
a.legend(loc='upper right',handlelength=1,fontsize=8.5)
b.legend(loc='upper left')
save(fig,'length')
fig,a,b=pair('(a)  Snake answer extraction','(b)  Accuracy on all Snake items',2,.43)
hist=read('historical_supervision')
for j,m in enumerate(['reasoning','answer-only']):
 t=[next(z for z in hist if z['task']==k and z['model']==m) for k in tasks]
 for ax,key in [(a,'missing'),(b,'correct')]:
  ax.bar(np.arange(5)+(j-.5)*.36,[int(z[key]) for z in t],.335,label=['Reasoning','Answer-only'][j],color=[G,B][j])
  ax.set_xticks(np.arange(5),tasks,fontsize=8.2)
a.set(ylabel='Missing answers (of 100)',ylim=(0,100));b.set(ylabel='Accuracy (%)',ylim=(0,55))
fig.legend(*a.get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,-.03),ncol=2)
save(fig,'supervision')
f,axs=plt.subplots(1,2,figsize=(6.95,1.62))
f.subplots_adjust(wspace=.82)
for ax,game,t,labels in zip(axs,['sokoban','maze'],['(a)  Sokoban','(b)  Maze'],
        [['Player after moves','Box after moves','Minimum moves','Player position','Manhattan dist.','Route choice'],
         ['Player position','Goal position','Route choice','Turn count','Legal moves','After one move']]):
    arr=[r for r in read('tasks') if r['game']==game]
    for i,r in enumerate(arr):
        p,q=float(r['left_pct']),float(r['right_pct'])
        ax.plot([p,q],[i,i],color='#A8B6C1',lw=1.4,zorder=2)
        ax.plot(p,i,'o',mec=G,mfc='white',ms=5,mew=1.2,zorder=3)
        ax.plot(q,i,'s',color=B,ms=4.5,zorder=4)
    ax.set_yticks(range(6),labels,fontsize=9.5)
    ax.set(xlim=(-3,104),ylim=(5.5,-.5),xticks=[0,25,50,75,100])
    ax.tick_params(axis='y',length=0)
    ax.set_title(t,loc='left')
    ax.grid(axis='x',lw=.6,color=L)
    ax.spines['left'].set_visible(False)
f.legend([Line2D([],[],ls='',marker='o',mec=G,mfc='white',ms=5),Line2D([],[],ls='',marker='s',color=B,ms=5)],
         ['Base','Compact-400'],ncol=2,loc='upper center',bbox_to_anchor=(.45,-.02),handlelength=1)
save(f,'id_tasks')
def boards(name,codes,labels):
    f,axes=plt.subplots(1,len(codes),figsize=(len(codes)*1.77,1.75))
    f.subplots_adjust(left=.01,bottom=.01,top=.88,right=.99,wspace=.075)
    for ax,code,title in zip(axes,codes,labels):
        ax.imshow(Image.open(D/'cases'/(code+'.png')),interpolation='none')
        ax.set_axis_off()
        ax.set_title(title,fontsize=10.2,pad=4)
    save(f,name)

boards('snake_cases','CDGB',['C   Head 1','D   Head 130','G   Length 22','B   Path 9'])
boards('state_cases','HEAF',['H   Snake 92','E   Maze 0','A   Sokoban 1','F   Sokoban 3'])
f,(a,b)=plt.subplots(1,2,figsize=(6.9,1.75),gridspec_kw={'width_ratios':[1.05,1]})
f.subplots_adjust(wspace=.47)
tab=read('by_size')
M=np.array([[float(next(r['delta'] for r in tab if r['tasks']==str(q) and r['grid']==str(n))) for n in [5,10,15]] for q in range(5)])
N=np.array([[int(r['pred_'+str(k)]) for k in range(4)] for r in read('action_counts')])
labels=['Edge','Body','Food','None']
for ax,arr,tx,ty,title in [(a,M,['5 × 5','10 × 10','15 × 15'],tasks,'(a)  Gain by grid size (pp)'),(b,N,labels,labels,'(b)  Action outcomes (count)')]:
    ax.set_title(title,pad=6,loc='left')
    for i in range(len(ty)):
        for j in range(len(tx)):
            v=arr[i,j]
            color=B if v>0 else O
            alpha=min(1,abs(v)/(62 if ax is a else 35))
            if v!=0:alpha=max(.115,alpha)
            ax.add_patch(plt.Rectangle((j-.49,i-.48),.98,.96,fc=color,alpha=alpha,lw=0))
            lab=(f'{v:+.1f}' if v else '0') if ax is a else str(v)
            ax.text(j,i,lab,ha='center',va='center',color='white' if alpha>.60 else K,fontsize=9.5)
    ax.set_xticks(range(len(tx)),tx)
    ax.set_yticks(range(len(ty)),ty)
    ax.set_xlim(-.5,len(tx)-.5)
    ax.set_ylim(len(ty)-.5,-.5)
    ax.spines[['bottom','left']].set_visible(False)
    ax.tick_params(length=0,pad=4)
b.set_xlabel('Predicted outcome')
b.set_ylabel('True outcome')
save(f,'grid_action')


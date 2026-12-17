from validation_metrics import read,stats,root
import json
from pathlib import Path
import sys

def select():
    rule=read(root/'rule.json')
    refdir=root.parent/'maze-path-count-01/dev-candidate'
    reference=read(refdir/'protocol.json')
    assert reference['model']==str(root.parent/rule['parent'])
    games={'sokoban':653,'maze':540}
    prior=stats(refdir,games)
    results={}
    valid=[]
    for label in rule['candidate_order']:
        arm,step=label.split('-')
        run=root/('dev-'+label)
        proto=read(run/'protocol.json')
        assert proto['model']==str(root/arm/('model-'+step))
        for key in ('version','test_manifest_sha256','evaluator_files','temperature','max_tokens'):
            assert reference[key]==proto[key],key
        result=stats(run,games)
        results[label]=result
        if result['mean']>rule['strict_macro_threshold'] and all(r['truncated']==r['missing']==0 for r in result['scores'].values()):
            valid.append(label)
    winner=max(valid,key=lambda label: results[label]['mean'],default=None)
    doc={'rule':rule,'parent':prior,'results':results,'winner':winner,'model':results[winner]['model'] if winner else None}
    with (root/'frozen.json').open('x') as f:json.dump(doc,f,indent=2)
    print(json.dumps(doc,indent=2))
    if winner:
        (root/'main-model').symlink_to(Path(doc['model']),target_is_directory=True)

def summarize():
    frozen=read(root/'frozen.json')
    run=root/'official-main'
    proto=read(run/'protocol.json')
    assert proto['model']==frozen['model']
    assert proto['model_files']==read(root/('dev-'+frozen['winner'])/'protocol.json')['model_files']
    official=stats(run,{'sokoban':503,'maze':504,'snake':500})
    scores=official['scores']
    official['domain_mean']=sum(scores[g]['correct']/scores[g]['n'] for g in ('sokoban','maze'))/2
    doc={'validation':frozen,'official':official}
    with (root/'results.json').open('x') as f:json.dump(doc,f,indent=2)
    print(json.dumps(official,indent=2))
if __name__=='__main__':
    if sys.argv[1]=='select':select()
    elif sys.argv[1]=='summarize':summarize()
    else:raise ValueError('Invalid mode')

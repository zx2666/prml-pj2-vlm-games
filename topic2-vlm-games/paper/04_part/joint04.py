"""Board-paired Maze questions and descriptive controls for the fixed course outputs.
Run after verify04.py and transfer.py. Only the Python standard library is needed.
"""
from collections import Counter, defaultdict
from transfer import read
from verify04 import save, require

def main():
    pairs = read('pairs')
    boards = defaultdict(dict)
    for item in pairs:
        if item['game'] == 'maze' and item['qid'] in ('3', '4'):
            require(item['qid'] not in boards[item['image']], item['uid'])
            boards[item['image']][item['qid']] = item
    require(len(boards) == 84, 'maze boards')
    checks = {v['image']: v for v in read('maze_check')}
    joint = []
    for im, items in sorted(boards.items()):
        route, turns = items['3'], items['4']
        require(checks[im]['path_uid'] == route['uid'] and checks[im]['turn_uid'] == turns['uid'], im)
        joint.append(dict(image=im, route_base=route['left_model_answer'],
            route_compact=route['right_model_answer'], route_target=route['target'],
            route_change=route['transition'], turns_base=turns['left_model_answer'],
            turns_compact=turns['right_model_answer'], turns_target=turns['target'],
            turns_change=turns['transition'], segments=checks[im]['segments']))
    save('maze_joint', joint)
    values = Counter((v['route_change'], v['turns_change']) for v in joint)
    require(values == {('gain','both_wrong'):58, ('gain','gain'):8, ('gain','loss'):4,
            ('both_right','both_wrong'):10, ('both_right','loss'):2, ('both_right','gain'):2}, 'maze cross-counts')
    print('Maze: 70 route gains -> 8 turn gains, 58 still wrong, 4 losses')
    actions = read('first_step')
    require(len(actions) == 100 and set(i['target'] for i in actions) == set('0123'), 'actions')
    control = []
    for model,key in [('Base','base'),('Compact-400','compact'),('Always body','constant')]:
        answers = [i[key] if key != 'constant' else '1' for i in actions]
        require(all(i in '0123' and len(i)==1 for i in answers),model)
        hits = [j for i,j in zip(answers,actions) if i==j['target']]
        control.append(dict(model=model, n=len(answers), body_answers=answers.count('1'),
            correct=len(hits), body_hits=sum(i['target']=='1' for i in hits),
            other_hits=sum(i['target']!='1' for i in hits),
            edge_first_n=sum(i['outside']=='1' for i in actions),
            edge_first_hits=sum(i['outside']=='1' for i in hits)))
    require([x['correct'] for x in control]==[38,37,45], 'action totals')
    require([x['edge_first_hits'] for x in control]==[1,0,0], 'edge totals')
    save('action_reference',control)
    print('Action comparison (descriptive):', control)
    snake = [i for i in pairs if i['game']=='snake']
    require(all(i['left_answer_extracted']==i['right_answer_extracted']=='True' for i in snake),'Snake extraction')
    require(sum(i['transition']=='gain' and i['left_answer_extracted']=='False' for i in pairs)==11,'missing')
    for group in ('01','234'):
        v=[i for i in snake if i['qid'] in group]
        print('Snake', group, Counter(i['transition'] for i in v))
    print('PASS')
if __name__ == '__main__':
    main()


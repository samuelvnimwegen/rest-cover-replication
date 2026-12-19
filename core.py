"""Recompute the main comparisons from the two input matrices, without loading stored results."""
import json,sys
from collections import defaultdict
from pathlib import Path
from math import prod
from fractions import Fraction
root=Path(__file__).resolve().parent/'data/joint-cover'
sys.path.insert(0,str(root))
from diagram import build,count
from exact import dist
from matched_scores import exchange

def solve(name,data):
    groups=data['rows']
    if isinstance(groups,list):groups={'files':groups}
    rows=[r for group in groups.values() for r in group]
    cost={r['id']:r['requests'] for r in rows}
    assert len(cost)==len(rows) and min(cost.values())>0
    owners=defaultdict(set)
    for group,tests in groups.items():
        for r in tests:
            for j in r['items']:owners[group,j].add(r['id'])
    hits={e:set(h) for e,h in data['hits'].items() if h}
    assert all(h<=cost.keys() for h in hits.values())
    requirements=list(owners.values())
    minimum,family=build(rows,requirements)
    report=dist(family,hits)
    recovery,ends=build(rows,requirements+list(hits.values()))
    for parts,price,needs in [(family,minimum,requirements),(ends,recovery,requirements+list(hits.values()))]:
        one=set().union(*(p[0] for p in parts))
        assert sum(cost[i] for i in one)==price and all(one&m for m in needs)
    ext=count(family,ends)
    assert sum(ext.values())==report['n']==prod(map(len,family))
    h=report['histogram']
    mean=Fraction(sum(k*v for k,v in h.items()),report['n'])
    assert len(hits)-sum(Fraction(x,report['n']) for x in report['missing'].values())==mean
    impossible=report['retained_by_none']
    conflicts=len(hits)-max(h)-impossible
    print(name,'| original calls',sum(cost.values()),'| minimum',minimum,'| covers',report['n'])
    print('  detected',len(hits),'| range',min(h),max(h),'| mean',mean,'| same-score exchange',exchange(family,hits)['exact'])
    print('  loss at worst cover: individually impossible',impossible,'+ conflicting',conflicts,'+ choice',max(h)-min(h))
    print('  joint minimum',recovery,'| starts reaching it by additions',ext.get(0,0))
    print('  score frequencies',dict(sorted(h.items())))
for filename in ('dev-links.json','benchmark/benchmark.json'):
    for name,data in json.loads((root/filename).read_bytes()).items():solve(name,data)

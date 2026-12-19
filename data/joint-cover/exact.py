"""Exact detection distributions over Cartesian products of optimal covers."""
from collections import Counter
import math
from fractions import Fraction
from ties import Suite,BranchCounter

class Parts(BranchCounter):
    def _part(self,need,tests):
        price,choices=super()._part(need,tests)
        self.parts_as_sets.append(sorted(choices))
        return price,choices

def split(rows):
    ids=[r['id'] for r in rows]
    blank={t:[] for t in ids}
    solver=Parts(Suite.build('group',rows,blank,blank))
    solver.parts_as_sets=[]
    result=solver.run()
    masks=[case.items for case in solver.suite.cases]
    unique=0
    for i in range(solver.suite.n_items):
        owners=[j for j,m in enumerate(masks) if m&(1<<i)]
        if len(owners)==1:unique|=1<<owners[0]
    parts=[[unique]]+solver.parts_as_sets
    assert math.prod(map(len,parts))==result.count
    return result.cost,[[[t for j,t in enumerate(ids) if choice>>j&1] for choice in p] for p in parts]

def avoid(parts,forbidden):
    return math.prod(sum(forbidden.isdisjoint(c) for c in part) for part in parts)

def union(vals):
    b=0
    for v in vals:b|=v
    return b

def dist(parts,hits):
    # Convert local choices to sets of detected changes with multiplicities.
    test_masks={}
    for i,tests in enumerate(hits.values()):
        for t in tests:test_masks[t]=test_masks.get(t,0)|(1<<i)
    todo=[Counter(union(test_masks.get(t,0) for t in c) for c in part) for part in parts]
    # Choose the next component with the fewest potentially shared open changes.
    states=Counter({(0,0):1})
    seen=peak=0
    while todo:
        masks=list(map(union,todo))
        def rank(i):
            after=union(masks[:i]+masks[i+1:])
            return (((seen|masks[i])&after).bit_count(),len(todo[i]),i)
        idx=min(range(len(todo)),key=rank)
        local=todo.pop(idx)
        seen|=masks.pop(idx)
        live=union(masks)
        out=Counter()
        for (m,score),n in states.items():
            for new,k in local.items():
                both=m|new
                out[both&live,score+(both&~live).bit_count()]+=n*k
        states=out
        peak=max(len(states),peak)
    assert all(m==0 for m,s in states)
    hist=dict(sorted((s,n) for (m,s),n in states.items()))
    total=math.prod(map(len,parts))
    assert sum(hist.values())==total
    miss={i:avoid(parts,set(ts)) for i,ts in hits.items() if ts}
    assert sum(k*v for k,v in hist.items())==sum(total-v for v in miss.values())
    return dict(n=total,base=len(miss),minimum=min(hist),maximum=max(hist),
        mean=float(Fraction(sum(k*v for k,v in hist.items()),total)),histogram=hist,peak=peak,
        retained_by_all=sum(n==0 for n in miss.values()),retained_by_none=sum(n==total for n in miss.values()),
        retained_by_some=sum(0<n<total for n in miss.values()),missing=miss)

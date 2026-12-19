"""Average edit exchanges conditional on the same score, over ordered pairs."""
from collections import Counter
from fractions import Fraction
from itertools import product, chain
from math import prod
from random import Random
from exact import split, union, dist
import json

def exchange(parts,hits):
    ref=dist(parts,hits)
    n=ref['n']
    # Each coefficient is at most n. With this radix, multiplication convolves
    # scores with no carry between coefficients, even for the final product.
    width=n.bit_length()
    digit=(1<<width)-1
    masks={}
    for i,tests in enumerate(hits.values()):
        for t in tests:masks[t]=masks.get(t,0)|(1<<i)
    todo=[Counter(union(masks.get(t,0) for t in c) for c in part) for part in parts]
    prefix=Counter({0:1})
    seen=0
    history=[]
    while todo:
        possible=list(map(union,todo))
        def rank(i):
            return (((seen|possible[i])&union(possible[:i]+possible[i+1:])).bit_count(),len(todo[i]),i)
        idx=min(range(len(todo)),key=rank)
        seen|=possible.pop(idx)
        future=union(possible)
        local=todo.pop(idx)
        history.append((prefix,local,future))
        nxt=Counter()
        for state,p in prefix.items():
            for new,c in local.items():
                together=state|new
                nxt[together&future]+=(c*p)<<(width*(together&~future).bit_count())
        prefix=nxt
    assert prefix=={0:sum(v<<(width*k) for k,v in ref['histogram'].items())}
    suffix={0:1}
    totals=Counter()
    for prefix,local,future in reversed(history):
        nxt=Counter()
        for state,p in prefix.items():
            for new,c in local.items():
                present=state|new
                final=present&~future
                after=(suffix[present&future]*c)<<(width*final.bit_count())
                nxt[state]+=after
                if final:totals[final]+=p*after
        suffix=nxt
    marg=[0]*len(hits)
    for mask,poly in totals.items():
        while mask:
            bit=mask&-mask
            marg[bit.bit_length()-1]+=poly
            mask-=bit
    numerator=denominator=0
    check=[0]*len(marg)
    for score,freq in ref['histogram'].items():
        x=[(t>>(width*score))&digit for t in marg]
        assert all(u<=freq for u in x) and sum(x)==score*freq
        check=[i+j for i,j in zip(check,x)]
        numerator+=sum(u*(freq-u) for u in x)
        denominator+=freq*freq
    assert all(check[i]==n-ref['missing'].get(e,n) for i,e in enumerate(hits))
    if n<=500:
        sets=[]
        for choice in product(*parts):
            ids=set(chain.from_iterable(choice))
            sets.append({k for k,ts in hits.items() if not ids.isdisjoint(ts)})
        cnt=diff=0
        for a,b in product(sets,repeat=2):
            if len(a)==len(b):cnt+=1;diff+=len(a-b)
        assert (cnt,diff)==(denominator,numerator)
    mean=Fraction(numerator,denominator)
    return dict(pairs=denominator,one_way=numerator,exact=str(mean),mean=float(mean))

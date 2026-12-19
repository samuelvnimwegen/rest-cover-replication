"""Count the intersection of one optimum family and the downward closure of another."""
import json, math
from collections import defaultdict, Counter
from functools import lru_cache
from pathlib import Path
from itertools import product
from random import Random
from exact import split

def build(rows,family):
    # Satisfying a subset of owners suffices for any superset of owners.
    keep=set(map(frozenset,family))
    required=sorted([sorted(a) for a in keep if not any(b<a for b in keep)])
    assert all(required) and required
    items=defaultdict(list)
    for j,a in enumerate(required):
        for i in a:
            items[i].append(j)
    return split([dict(t,items=items[t['id']]) for t in rows if t['id'] in items])

def count(first,second):
    # A node denotes the union of its low family and its high family with
    # row i added to each member. 0 denotes no sets, 1 just the empty set.
    order=[]
    for family in [first,second]:
        used=set(order)
        for block in family:
            rows=sorted({x for choice in block for x in choice})
            order.extend(x for x in rows if x not in used)
            used.update(rows)
    rank={x:j for j,x in enumerate(order)}
    assert len(rank)==len(order)
    end=len(rank)
    nodes=[(end,0,0),(end,1,0)]
    index={}
    def node(i,left,right):
        if not right:return left
        assert i<min(nodes[left][0],nodes[right][0])
        key=i,left,right
        if key not in index:
            index[key]=len(nodes)
            nodes.append(key)
        return index[key]
    @lru_cache(None)
    def union(a,b):
        if a==b or not b:return a
        if not a:return b
        i,l,h=nodes[a]
        j,s,t=nodes[b]
        if i>j:return union(b,a)
        if i<j:return node(i,union(l,b),h)
        return node(i,union(l,s),union(h,t))
    @lru_cache(None)
    def cross(a,b):
        if not a or not b:return 0
        if a==1:return b
        if b==1:return a
        i,l,h=nodes[a]
        j=nodes[b][0]
        if i>j:return cross(b,a)
        assert i<j
        return node(i,cross(l,b),cross(h,b))
    def construct(family):
        top=1
        for block in reversed(family):
            sub=0
            for choice in block:
                cell=1
                for i in sorted((rank[t] for t in choice),reverse=True):
                    cell=node(i,0,cell)
                sub=union(sub,cell)
            top=cross(top,sub)
        return top
    @lru_cache(None)
    def downward(a):
        if a<2:return a
        i,l,h=nodes[a]
        return node(i,union(downward(l),downward(h)),downward(h))
    @lru_cache(None)
    def intersect(a,b):
        if a==b:return a
        if not a or not b:return 0
        i,l,h=nodes[a]
        j,s,t=nodes[b]
        if i<j:return intersect(l,b)
        if i>j:return intersect(a,s)
        return node(i,intersect(l,s),intersect(h,t))
    @lru_cache(None)
    def number(x):
        if x<2:return x
        _,l,h=nodes[x]
        return number(l)+number(h)
    a,b=construct(first),construct(second)
    assert number(a)==math.prod(map(len,first)) and number(b)==math.prod(map(len,second))
    @lru_cache(None)
    def within(a,b,k):
        # Return the subfamily of a within k removals of at least one set in b.
        if k<0 or a==0 or b==0:return 0
        if a==1:return 1
        i,l,h=nodes[a]
        j,s,t=nodes[b]
        if i<j:return node(i,within(l,b,k),within(h,b,k-1))
        if i>j:return within(a,union(s,t),k)
        return node(i,within(l,union(s,t),k),union(within(h,t,k),within(h,s,k-1)))
    counts={}
    prev=0
    for k in range(len(order)+1):
        possible=within(a,b,k)
        if k==0:assert possible==intersect(a,downward(b))
        total=number(possible)
        assert prev<=total<=number(a)
        if total>prev:counts[k]=total-prev
        prev=total
        if total==number(a):break
    assert sum(counts.values())==number(a)
    for f in (union,cross,downward,intersect,number,within):f.cache_clear()
    return counts

def verify(data):
    groups=data['rows']
    if isinstance(groups,list):groups={'file':groups}
    rows=[r for group in groups.values() for r in group]
    owners=defaultdict(set)
    for g,rs in groups.items():
        for r in rs:
            for i in r['items']:owners[g,i].add(r['id'])
    base=list(owners.values())
    cost,F=build(rows,base)
    full,G=build(rows,base+[v for v in data['hits'].values() if v])
    hist=count(F,G)
    good=hist.get(0,0)
    f,g=math.prod(map(len,F)),math.prod(map(len,G))
    assert 0<=good<=f
    if f*g<=200000:
        expand=lambda parts:[set().union(*c) for c in product(*parts)]
        joint=expand(G)
        assert hist==Counter(min(len(s-t) for t in joint) for s in expand(F))
    return dict(minimum=cost,recovery=full,starts=f,ends=g,extendible=good,distance=hist)

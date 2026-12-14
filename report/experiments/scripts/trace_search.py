"""Trace actual expansions separately from timing. Run from the project root."""
import csv, heapq, itertools, sys
from pathlib import Path
from statistics import median
from timeit import repeat
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from tests import benchmark as b
from Sourcecode.algorithms.a_star_search import heuristic
import networkx as nx
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1] / 'results' / 'rerun'
out.mkdir(exist_ok=True,parents=True)
class Trace(dict):
    def __init__(self,graph,start):
        super().__init__(graph)
        self.start=start
        self.passes=[]
    def get(self,v,default=None):
        if v==self.start:self.passes.append([])
        self.passes[-1].append(v)
        return super().get(v,default)
_,g,a,_,cost=next(b.real_scenarios())
s,goals,_,_,cap,xy=a
A,I=Trace(g,s),Trace(g,s)
assert b.a_star_search(A,*a)[2]==cost
assert b.ida_star_search(I,*a,timeout_seconds=None)[2]==cost
U=set().union(*I.passes)
X=set(A.passes[0])
net=nx.DiGraph()
net.add_weighted_edges_from((u,v,w) for u in g for v,w in g[u])
d=nx.single_source_dijkstra_path_length(net,s,cutoff=cost+1e-9)
fs={v:l+heuristic(v,list(goals),xy) for v,l in d.items() if v not in goals}
print('A, union, final, symdiff union, symdiff final',len(X),len(U),len(set(I.passes[-1])),len(X^U),len(X^set(I.passes[-1])))
print('distinct f, under, ties',len(set(fs[v] for v in U)),sum(x<cost-1e-9 for x in fs.values()),sum(abs(x-cost)<=1e-9 for x in fs.values()))
print('distinct sum, all, final, first 5',sum(len(set(x)) for x in I.passes),sum(map(len,I.passes)),len(I.passes[-1]),[len(set(x)) for x in I.passes[:5]])
seen=set()
assert X==U and len(X)==299
assert len(I.passes)==299 and len(set(I.passes[-1]))==291
assert sum(map(len,I.passes))==195609
assert sum(len(set(x)) for x in I.passes)==44842
previous=-1
with (out/'trace.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['pass','distinct','reads','new','first_seen_f_km'])
 for j,l in enumerate(I.passes,1):
    new=set(l)-seen;seen.update(l)
    assert len(new)==1
    value=fs[next(iter(new))]
    assert value>previous
    previous=value
    w.writerow([j,len(set(l)),len(l),len(new),' '.join(str(fs[v]) for v in new)])
def greedy(graph,start,targets,budget,rating,limit,coords):
    seq=itertools.count()
    queue=[(heuristic(start,list(targets),coords),next(seq),0,start)]
    best={start:0}
    while queue:
        _,_,length,u=heapq.heappop(queue)
        if best[u]<length:continue
        if u in targets:return length
        for v,w in graph.get(u,()):
            t=length+w
            if t<=limit and t<best.get(v,float('inf')):
                best[v]=t
                heapq.heappush(queue,(heuristic(v,list(targets),coords),next(seq),t,v))
_,graph,args,_,_=next(c for c in b.scenarios() if c[0]=='multiple-goals')
with (out/'greedy.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['algorithm','meters','expanded','median_ms'])
 for name,fn in [('Greedy',greedy),*b.MODELS.items()]:
    G=b.CountingGraph(graph)
    r=fn(G,*args)
    row=[name,1000*(r if fn==greedy else r[2]),G.expanded,median(repeat(lambda:fn(graph,*args),number=1,repeat=10))*1000]
    print(row);w.writerow(row)

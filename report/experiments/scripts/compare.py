"""Run from repository root with Python 3.11 and Sourcecode/requirements.txt installed."""
from pathlib import Path
import csv, math, random, sys, statistics as st, types, time
from functools import lru_cache
from scipy.spatial import cKDTree
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from tests import benchmark as b
from Sourcecode.map_service import map_loader as ml
from Sourcecode.algorithms import a_star_search as ast
from Sourcecode.algorithms.routing import run_single_algorithm as run,Status
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1] / 'results' / 'rerun'
out.mkdir(parents=True,exist_ok=True)
roads,coords,groups=ml.load_map_data(b.DATA/'hanoi_walk.graphml',b.DATA/'restaurants.json')

# Keep the application implementation intact. Only change the heuristic lookup.
def xyz(point):
    lat,lon=map(math.radians,point)
    return math.cos(lat)*math.cos(lon), math.cos(lat)*math.sin(lon),math.sin(lat)
def variant(indexed):
    def search(g,start,places,budget,rating,limit,points):
        goals=None
        tree=None
        @lru_cache(maxsize=None)
        def lookup(v):
            if not indexed: return ast.heuristic(v,goals,points)
            _,i=tree.query(xyz(points[v]))
            return ast.haversine_distance(points[v],points[goals[i]])
        def h(v,targets,positions):
            nonlocal goals,tree
            if positions is None: return 0.
            if goals is None:
                goals=targets
                if indexed: tree=cKDTree([xyz(points[n]) for n in goals])
            return lookup(v)
        f=ast.a_star_search
        fn=types.FunctionType(f.__code__,dict(f.__globals__,heuristic=h),f.__name__,f.__defaults__)
        return fn(g,start,places,budget,rating,limit,points)
    return search
cache=variant(False)
index=variant(True)
def zero(*args):return ast.a_star_search(*args[:-1],None)
def check(r,ref,g,a):
    if r.status in (Status.TIMEOUT,Status.DEPTH_LIMIT):return
    assert r.status==ref.status
    if r.route:
        goal,path,km=r.route
        assert goal==path[-1] and goal in a[1] and path[0]==a[0] and km<=a[4]+1e-9
        assert math.isclose(km,ref.route.distance_km,abs_tol=1e-9)
        assert math.isclose(km,sum(dict(g[u])[v] for u,v in zip(path,path[1:])),abs_tol=1e-9)
class Trace(b.CountingGraph):
    def __init__(self,g,start):
        super().__init__(g)
        self.start=start
        self.passes=0
        self.nodes=set()
    def get(self,node,default=None):
        self.passes+=node==self.start
        self.nodes.add(node)
        return super().get(node,default)
def stats(xs):
    q=st.quantiles(xs,n=4,method='inclusive')
    return [round(v,6) for v in q]
def table(file,fields,items):
    with open(out/file,'w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(fields);w.writerows(items)
def paired():
    rows=[]
    for n,g,a,status,km in b.real_scenarios():
        if km is None:continue
        ref=run(b.ucs_search,g,*a)
        variants={'scan':ast.a_star_search,'cache':cache,'index':index,'zero':zero}
        times={k:[] for k in variants}
        for i in range(12):
            names=list(variants)
            for k in names[i%4:]+names[:i%4]:
                r=run(variants[k],g,*a)
                check(r,ref,g,a);times[k].append(r.elapsed_ms)
        for k,fn in variants.items():
            calls=0
            orig=ast.haversine_distance
            def counter(*v):
                nonlocal calls
                calls+=1
                return orig(*v)
            tg=Trace(g,a[0])
            ast.haversine_distance=counter
            try: check(run(fn,tg,*a),ref,g,a)
            finally:ast.haversine_distance=orig
            rows.append([n,k,calls,tg.expanded,*stats(times[k]),' '.join(map(str,times[k]))])
        tr=Trace(g,a[0]);check(run(b.ida_star_search,tr,*a),ref,g,a)
        print(n,'IDA* passes / distinct / total',tr.passes,len(tr.nodes),tr.expanded,flush=True)
        with open(out/'passes.csv','a' if n!='default' else 'w') as f:
            if n=='default':f.write('case,passes,distinct,expanded\n')
            f.write(f'{n},{tr.passes},{len(tr.nodes)},{tr.expanded}\n')
    table('paired.csv',['case','mode','haversine','expanded','q1','median','q3','samples_ms'],rows)

def sample():
    rng=random.Random(3160)
    starts=rng.sample(sorted(roads),24)
    records=[]
    for i,node in enumerate(starts):
        for case,budget,rating,cap in b.REAL_CASES[:2]+[('short',100000,3,0.8)]:
            g,xy,local=ml.extract_subgraph(roads,coords,groups,coords[node],cap)
            g,a=b.prepare(g,xy,local,node,budget,rating,cap)
            ref=run(b.ucs_search,g,*a)
            models=list(b.MODELS.items())+[('indexed',index)]
            rng.shuffle(models)
            for k,fn in models:
                trials=[]
                for j in range(3):
                    r=run(fn,g,*a)
                    check(r,ref,g,a)
                    if r.status in (Status.TIMEOUT,Status.DEPTH_LIMIT):break
                    trials.append(r.elapsed_ms)
                completed=len(trials)==3
                tr=Trace(g,node)
                if completed:
                    counted=run(fn,tr,*a)
                    check(counted,ref,g,a)
                records.append([node,*coords[node],case,budget,rating,cap,len(a[1]),k,r.status.name,
                    r.route.distance_km*1000 if r.route else '',st.median(trials) if completed and r.route else '',
                    tr.expanded if completed and counted.route else '', ' '.join(map(str,trials))])
        table('origins.csv',['node','lat','lon','case','budget','rating','cap_km','goals','algorithm','status','meters','ms','expanded','samples_ms'],records)
        print(i+1,len(records),flush=True)
if __name__ == '__main__':
    paired()
    sample()

"""From the project root: python report/experiments/scripts/evaluate.py [output directory]."""
import csv, hashlib, json, math, platform, random, sys
from pathlib import Path
from statistics import median
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tests import benchmark as b
from Sourcecode.map_service import map_loader as ml
from Sourcecode.algorithms.routing import Status, run_single_algorithm

out = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1] / 'results' / 'rerun'
out.mkdir(parents=True, exist_ok=True)
stats = dict(python=sys.version, os=platform.platform(), cpu=platform.processor(),
             osmnx=ml.ox.__version__, networkx=ml.nx.__version__)
for f in ['hanoi_walk.graphml','hanoi_walk.pkl','restaurants.json']:
    p=b.DATA/f
    if p.exists():
        stats[f]=hashlib.sha256(p.read_bytes()).hexdigest()
places=json.loads((b.DATA/'restaurants.json').read_text(encoding='utf8'))
stats['eligible']=sum(p['price']<=50000 and p['rating']>=4 for p in places)

# Independent enumeration of all simple paths to a first goal.
def paths(g, u, seen, cost):
    if u in (5,6):
        yield cost
        return
    for v,w in g[u]:
        if v not in seen:
            yield from paths(g,v,seen|{v},cost+w)
rng=random.Random(3160)
matches=feasible=0
for _ in range(16):
    xy={i:(21+rng.random()*.001,105+rng.random()*.001) for i in range(7)}
    g={i:[(j,rng.randint(2,9)/10) for j in xy if i!=j and rng.random()<.32] for i in xy}
    best=min(paths(g,0,{0},0),default=math.inf)
    for limit in (.5,1.5):
        feasible+=best<=limit+1e-9
        for fn in b.MODELS.values():
            r=fn(g,0,{5:b.PLACES[4],6:b.PLACES[4]},100000,4.2,limit,xy)
            if best<=limit+1e-9:
                assert r and r[0] in (5,6) and r[1][0]==0 and r[1][-1]==r[0]
                assert math.isclose(best,r[2]) and math.isclose(best,sum(dict(g[u])[v] for u,v in zip(r[1],r[1][1:])))
            else:
                assert r is None
            matches+=1
stats.update(matches=matches,feasible=feasible)

def corridor(n):
    xy={i:(21+i*.0008,105) for i in range(5)}
    graph={0:[]}
    for i in range(1,5+n):
        parent=i-1 if i<=4 else 0
        if i>4:
            xy[i]=(20.9992,105)
        graph[parent].append((i,.1))
        graph[i]=[(parent,.1)]
    return 'branches-'+str(n),graph,(0,{4:b.PLACES[4]},100000,4.2,1,xy),Status.FOUND,.4

rows=[]
order_rng=random.Random(3160)
def run(case,group):
    name,graph,args,status,km=case
    names=list(b.MODELS)
    samples={k:[] for k in names}
    for j in range(23):
        order_rng.shuffle(names)
        for k in names:
            r=run_single_algorithm(b.MODELS[k],graph,*args)
            assert r.status==status
            if r.route: assert math.isclose(r.route.distance_km,km)
            if j>=3 and status!=Status.NO_ELIGIBLE:
                samples[k].append(r.elapsed_ms)
    for model,fn in b.MODELS.items():
        instrument=b.CountingGraph(graph)
        result=run_single_algorithm(fn,instrument,*args)
        assert result.status==status
        route=result.route
        if route:
            assert math.isclose(route.distance_km,km)
            assert route.path[0]==args[0] and route.goal==route.path[-1] and route.goal in args[1]
            edges=[dict(graph[u])[v] for u,v in zip(route.path,route.path[1:])]
            assert math.isclose(sum(edges),km) and km<=args[4]+1e-9
            if group=='OSM' and name=='default' and model=='UCS':
                stats['example']=[args[1][route.goal],edges,[args[-1][v] for v in route.path]]
        times=samples[model]
        rows.append(dict(group=group,case=name,model=model,status=status.name,goals=len(args[1]),
                         meters=km*1000 if route else '',expanded=instrument.expanded,
                         median_ms=median(times) if times else "",samples_ms=' '.join(map(str,times))))
for case in b.scenarios(): run(case,'offline')
for n in (0,12,48,96): run(corridor(n),'corridor')

assert (b.DATA/'hanoi_walk.pkl').exists() or (b.DATA/'hanoi_walk.graphml').exists()
roads,points,groups=ml.load_map_data(b.DATA/'hanoi_walk.graphml',b.DATA/'restaurants.json')
gaps=[b.haversine_distance(points[u],points[v])-w for u in roads for v,w in roads[u] if u<v]
stats.update(nodes=len(roads),edges=len(gaps),violations=sum(x>1e-9 for x in gaps),max_gap_m=max(gaps)*1000)
start=ml.find_nearest_node(points,ml.DEFAULT_CENTER)
stats['full']=[]
for case,(_,budget,rating,cap) in zip(b.real_scenarios(),b.REAL_CASES):
    run(case,'OSM')
    graph,args=b.prepare({n:list(a) for n,a in roads.items()},points.copy(),groups,start,budget,rating,cap,ml.DEFAULT_CENTER)
    r=run_single_algorithm(b.ucs_search,graph,*args)
    stats['full'].append([case[0],len(case[1])-len(case[2][1])-1,len(args[1]),r.status.name,r.route.distance_km if r.route else None])
    assert (case[4] is None and not r.route) or math.isclose(case[4],r.route.distance_km)
with (out/'results.csv').open('w',newline='',encoding='utf8') as f:
    writer=csv.DictWriter(f,fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
(out/'audit.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
print(len(rows), 'rows',stats['full'])

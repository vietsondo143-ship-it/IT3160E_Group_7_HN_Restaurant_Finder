"""Cross-check the sampled runs on the full graph without the project's search or venue selection."""
import json, csv, math, statistics as st, sys
from pathlib import Path
import networkx as nx
from scipy.spatial import cKDTree
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root))
from Sourcecode.algorithms.a_star_search import haversine_distance as gap
from Sourcecode.map_service import map_loader as ml
directory=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1] / 'results' / 'rerun'
data=root/'Sourcecode/data'
roads,points=ml._load_or_download_base_graph(data/'hanoi_walk.graphml')
G=nx.Graph()
G.add_weighted_edges_from((u,v,w) for u in roads for v,w in roads[u])
nodes=list(points)
tree=cKDTree([points[n] for n in nodes])
destinations=[]
for p in json.loads((data/'restaurants.json').read_text(encoding='utf8')):
    xy=p['lat'],p['lng']
    node=nodes[tree.query(xy)[1]]
    destinations.append((node,p['price'],p['rating'],gap(points[node],xy)))
rows=list(csv.DictReader((directory/'origins.csv').open()))
models=('UCS','A*','IDA*','zero','cache','indexed','ALT','hybrid')
assert len(rows)==72*len(models)
assert len({(r['node'],r['case'],r['algorithm']) for r in rows})==len(rows)
assert all(len(r['samples_ms'].split())==20 for r in rows)
profile={}
limits={}
for row in rows:
    node=int(row['node'])
    limits[node]=max(limits.get(node,0),float(row['cap_km']))
ref={}
for r in rows:
    n=int(r['node'])
    if n not in profile:
        profile[n]=nx.single_source_dijkstra_path_length(G,n,cutoff=limits[n]+1e-9)
    d=profile[n]
    best=min((d[u]+a for u,p,q,a in destinations if u in d and p<=int(r['budget']) and q>=float(r['rating'])),default=math.inf)
    if best<=float(r['cap_km'])+1e-9:
        assert r['status']=='FOUND' and math.isclose(1000*best,float(r['meters']),abs_tol=1e-6)
        ref[n,r['case']]=1000*best
    else:
        assert r['status'] in ('NO_PATH','NO_ELIGIBLE')
        ref[n,r['case']]=None
assert len(ref)==72
expanded = {(int(r['node']), r['case'], r['algorithm']): int(r['expanded'])
            for r in rows if r['status'] == 'FOUND'}
savings = [1 - expanded[node, case, 'A*'] / expanded[node, case, 'UCS']
           for (node, case), distance in ref.items() if distance is not None]
print(f'Paired median A* expansion reduction vs UCS ({len(savings)} routes): {st.median(savings):.1%}')
print('Matched',len(ref),'full graph queries. Feasible:',sum(x!=None for x in ref.values()))
with (directory/'independent.csv').open('w',newline='') as f:
    wr=csv.writer(f)
    wr.writerow(['node','case','full_meters'])
    for (n,c),v in sorted(ref.items()):wr.writerow([n,c,v])
with (directory/'summary.csv').open('w',newline='') as f:
    wr=csv.writer(f)
    wr.writerow(['method','q1_ms','median_ms','q3_ms','median_expanded','median_us_per_expansion','R_squared','p95_ms','found'])
    for model in models:
        subset=[r for r in rows if r['status']=='FOUND' and r['algorithm']==model]
        t=[float(r['ms']) for r in subset]
        e=[int(r['expanded']) for r in subset]
        wr.writerow([model,*st.quantiles(t,n=4,method='inclusive'),st.median(e),
                     st.median([1000*x/y for x,y in zip(t,e)]),st.correlation(t,e)**2,
                     st.quantiles(t,n=100,method="inclusive")[94],len(t)])

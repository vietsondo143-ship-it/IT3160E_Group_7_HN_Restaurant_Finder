"""Fixed-optimum goal sweep and price sensitivity on the submission snapshot."""
import json
import networkx as nx
from compare import (b, ml, roads, coords, groups, ast, cache, index, run, check,
                     Trace, table, csv, random, st, Path, math, out)

results = Path(__file__).resolve().parents[1] / 'results'
G = nx.Graph()
G.add_nodes_from(roads)
G.add_weighted_edges_from((u,v,w) for u in roads for v,w in roads[u])
print('Components', nx.number_connected_components(G), flush=True)
with (b.DATA/'restaurants_hanoi.csv').open(encoding='utf-8-sig') as f:
    catalog = {int(r['foody_id']):r for r in csv.DictReader(f)}
items = json.loads((b.DATA/'restaurants.json').read_text(encoding='utf8'))
source = {(p['lat'],p['lng'],p['name']):catalog[p['foody_id']] for p in items}
assert len(source)==len(items)==984
print('Inactive flags',sum(r['source_is_inactive']=='True' for r in source.values()))
g, args = b.prepare({u:list(v) for u,v in roads.items()},coords.copy(),groups,
                    next(iter(roads)),float(10**12),0,100)
_, goals, budget, rating, cap, points = args
with (results/'origins.csv').open() as f:
    queries = [r for r in csv.DictReader(f) if r['algorithm']=='UCS']
prices = []
for r in queries:
    node = int(r['node'])
    d = nx.single_source_dijkstra_path_length(G,node,cutoff=float(r['cap_km'])+1e-9)
    row = [node,r['case']]
    for field in ['price_min','price','price_max']:
        options = []
        for u in d.keys() & groups.keys():
            for p in groups[u]:
                xy = p['lat'],p['lng']
                record = source[(*xy,p['name'])]
                assert float(record['price'])==p['price']
                cost = d[u]+ast.haversine_distance(coords[u],xy)
                if (float(record[field])<=int(r['budget']) and p['rating']>=float(r['rating'])
                        and cost<=float(r['cap_km'])+1e-9):
                    options.append((cost*1000,record['foody_id']))
        row.extend(min(options,default=('','')))
    assert (not r['meters'] and row[4]=='') or math.isclose(row[4],float(r['meters']),abs_tol=1e-6)
    prices.append(row)
table('prices.csv',['node','case','min_m','min_id','mid_m','mid_id','max_m','max_id'],prices)
for j in (2,4,6):
    print(j,sum(r[j]!='' for r in prices),sum(r[j]!=r[4] for r in prices),flush=True)

rng = random.Random(3160)
starts = rng.sample(sorted(roads),50)
rows = []
summary = []
for node in starts:
    start = ('start',node)
    g[start] = [(node,0.)]
    points[start] = coords[node]
    ref = run(b.ucs_search,g,start,goals,budget,rating,cap,points)
    target = ref.route.goal
    rest = [v for v in goals if v!=target]
    rng.shuffle(rest)
    sizes = [1,5,10,25,50,100,250,500]
    rng.shuffle(sizes)
    for k in sizes:
        selected = {v:goals[v] for v in [target]+rest[:k-1]}
        assert len(selected)==k
        # Unselected access leaves are absent for every method.
        graph = roads.copy()
        graph[start] = g[start]
        for v in selected:
            graph[v]=[]
            graph[v[1]]=g[v[1]]
        a = start,selected,budget,rating,cap,points
        models = dict(UCS=b.ucs_search,scan=ast.a_star_search,cache=cache,index=index)
        times = {name:[] for name in models}
        order = list(models)
        for repeat in range(23):
            rng.shuffle(order)
            for name in order:
                r = run(models[name],graph,*a)
                check(r,ref,graph,a)
                if repeat>=3:
                    times[name].append(r.elapsed_ms)
        for name,fn in models.items():
            tr = Trace(graph,start)
            original = ast.haversine_distance
            calls = [0]
            def count(*args):
                calls[0]+=1
                return original(*args)
            ast.haversine_distance=count
            try:
                check(run(fn,tr,*a),ref,graph,a)
            finally:
                ast.haversine_distance=original
            rows.append([node,k,name,ref.route[2]*1000,tr.expanded,calls[0],
                         st.median(times[name]),st.median(times['UCS'])/st.median(times[name]),
                         ' '.join(map(str,times[name]))])
    print(node,len(rows),flush=True)
table('sweep.csv',['node','K','method','meters','expanded','haversine','ms','speedup','samples_ms'],rows)
for k in sorted(sizes):
    for name in models:
        group=[r for r in rows if r[1:3]==[k,name]]
        ratios=[r[7] for r in group]
        boot=sorted(st.median(rng.choices(ratios,k=len(group))) for _ in range(5000))
        summary.append([k,name,*[st.median(r[j] for r in group) for j in range(4,8)],
                        boot[124],boot[4874],sum(v>1 for v in ratios)])
table('sweep_summary.csv',['K','method','expanded','haversine','ms','speedup','lo','hi','wins'],summary)

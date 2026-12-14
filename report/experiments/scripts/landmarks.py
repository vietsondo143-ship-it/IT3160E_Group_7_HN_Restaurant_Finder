"""Paired ALT experiment. Read the original query IDs and validate against full-map costs."""
from array import array
from bisect import bisect_left
from time import perf_counter
from pathlib import Path
import json
import networkx as nx
from compare import (ast, b, cache, check, coords, csv, groups, index, math, ml,
                     out, random, roads, run, st, table, Trace, types, zero, Status)

results = Path(__file__).resolve().parents[1] / 'results'
def read(name):
    with (results/name).open(encoding='utf8') as f:
        return list(csv.DictReader(f))

# Farthest-first selection in the undirected road metric.
def preprocess():
    graph = nx.Graph()
    graph.add_weighted_edges_from((u,v,w) for u in roads for v,w in roads[u])
    ids = sorted(roads)
    nearest = dict.fromkeys(ids, math.inf)
    landmarks, columns = [], []
    for _ in range(8):
        landmark = max(ids, key=nearest.get)
        dist = nx.single_source_dijkstra_path_length(graph, landmark)
        landmarks.append(landmark)
        columns.append(array('d', (dist[v] for v in ids)))
        for v in ids:
            nearest[v] = min(nearest[v], dist[v])
    return landmarks, {v:i for i,v in enumerate(ids)}, columns

t0 = perf_counter()
landmarks, positions, columns = preprocess()
prep_ms = 1000*(perf_counter()-t0)
info = dict(landmarks=landmarks, prep_ms=prep_ms,
            distance_bytes=sum(len(col)*col.itemsize for col in columns))
print(info, flush=True)
(out/'landmarks.json').write_text(json.dumps(info,indent=2))

def make_bound(g, targets):
    # Each virtual goal is a leaf with exactly one access edge.
    access = [(positions[v[1]],dict(g[v[1]])[v]) for v in targets]
    vectors = [(col,sorted(col[i]+a for i,a in access)) for col in columns]
    saved = {}
    def h(v, goals, xy):
        if v not in positions:  # virtual start or goal
            return 0.
        if v not in saved:
            i = positions[v]
            bound = 0.
            for col, values in vectors:
                x = col[i]
                j = bisect_left(values,x)
                left = x-values[j-1] if j else math.inf
                right = values[j]-x if j<len(values) else math.inf
                bound = max(bound,min(left,right))
            saved[v] = bound
        return saved[v]
    return h

def alt(g,start,targets,budget,rating,cap,xy):
    # b.prepare already filtered the restaurants. Charge all query setup to ALT.
    f = ast.a_star_search
    fn = types.FunctionType(f.__code__,dict(f.__globals__,heuristic=make_bound(g,targets)))
    return fn(g,start,targets,budget,rating,cap,xy)

def map_data():
    _,g,a,_,_ = next(b.real_scenarios())
    traces = {}
    for method,fn in [('UCS',b.ucs_search),('A*',ast.a_star_search)]:
        tr = Trace(g,a[0])
        result = run(fn,tr,*a)
        assert result.status==Status.FOUND
        traces[method] = sorted(v for v in tr.nodes if v in coords)
        assert len(traces[method])+1==tr.expanded
        traces[method+' path'] = [a[-1][v] for v in result.route.path]
    lat,lon = ml.DEFAULT_CENTER
    keep = {v for v,(x,y) in coords.items() if abs(x-lat)<.012 and abs(y-lon)<.013}
    assert all(set(traces[m])<=keep for m in ('UCS','A*'))
    traces['points'] = {v:coords[v] for v in sorted(keep)}
    traces['edges'] = [(u,v) for u in sorted(keep) for v,_ in roads[u] if u<v and v in keep]
    (out/'expansions.json').write_text(json.dumps(traces,separators=(',',':')))

map_data()
methods = dict(zero=zero,scan=ast.a_star_search,cache=cache,index=index,ALT=alt)
refs = {(r['node'],r['case']):r['full_meters'] for r in read('independent.csv')}
rng = random.Random(3160)
rows = []
for row in read('origins.csv'):
    if row['algorithm']!='UCS':
        continue
    node = int(row['node'])
    cap = float(row['cap_km'])
    g,xy,local = ml.extract_subgraph(roads,coords,groups,coords[node],cap)
    g,a = b.prepare(g,xy,local,node,int(row['budget']),float(row['rating']),cap)
    ref = run(b.ucs_search,g,*a)
    meters = refs[row['node'],row['case']]
    assert (not meters and ref.status==Status.NO_PATH) or (meters and abs(ref.route[2]*1000-float(meters))<1e-6)
    h = make_bound(g,a[1])
    assert all(h(u,None,None)<=w+h(v,None,None)+1e-9 for u in g for v,w in g[u])
    times = {k:[] for k in methods}
    order = list(methods)
    for j in range(23):
        rng.shuffle(order)
        for k in order:
            r = run(methods[k],g,*a)
            assert r.status==ref.status
            check(r,ref,g,a)
            if j>=3:
                times[k].append(r.elapsed_ms)
    for k,fn in methods.items():
        tr = Trace(g,a[0])
        r = run(fn,tr,*a)
        assert r.status==ref.status
        check(r,ref,g,a)
        rows.append([node,row['case'],len(a[1]),k,r.status.name,meters,tr.expanded,
                     st.median(times[k]),' '.join(map(str,times[k]))])
assert len(rows)==360
table('alt.csv',['node','case','goals','method','status','reference_m','expanded','ms','samples_ms'],rows)
summary = []
for k in methods:
    group = [r for r in rows if r[3]==k and r[4]=='FOUND']
    times = [r[7] for r in group]
    summary.append([k,len(group),st.median(times),st.quantiles(times,n=100,method='inclusive')[94],
                    st.median(r[6] for r in group)])
print(summary)
table('alt_summary.csv',['method','found','median_ms','p95_ms','median_expanded'],summary)

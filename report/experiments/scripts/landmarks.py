"""Unified paired search benchmark. Run validate.py next for full-map checks."""
from array import array
from bisect import bisect_left
from time import perf_counter
from scipy.spatial import cKDTree
from compare import xyz
import json
import networkx as nx
from compare import (ast, b, cache, check, coords, csv, groups, index, math, ml,
                     out, random, roads, run, st, table, Trace, types, zero, Status)

# Farthest-first selection in the undirected road metric.
def preprocess(count=8):
    graph = nx.Graph()
    graph.add_weighted_edges_from((u,v,w) for u in roads for v,w in roads[u])
    ids = sorted(roads)
    nearest = dict.fromkeys(ids, math.inf)
    landmarks, columns = [], []
    for _ in range(count):
        landmark = max(ids, key=nearest.get)
        dist = nx.single_source_dijkstra_path_length(graph, landmark)
        landmarks.append(landmark)
        columns.append(array('d', (dist[v] for v in ids)))
        for v in ids:
            nearest[v] = min(nearest[v], dist[v])
    return landmarks, {v:i for i,v in enumerate(ids)}, columns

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

def hybrid_bound(g, targets, xy):
    landmark = make_bound(g, targets)
    leaves = list(targets)
    tree = cKDTree([xyz(xy[v]) for v in leaves])
    saved = {}
    def bound(v, goals, points):
        if v not in saved:
            _, i = tree.query(xyz(points[v]))
            geographic = ast.haversine_distance(points[v], points[leaves[i]])
            saved[v] = max(geographic, landmark(v, goals, points))
        return saved[v]
    return bound

def hybrid(g,start,targets,budget,rating,cap,xy):
    f = ast.a_star_search
    h = hybrid_bound(g,targets,xy)
    fn = types.FunctionType(f.__code__,dict(f.__globals__,heuristic=h))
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

if __name__ == '__main__':
    t0 = perf_counter()
    landmarks, positions, columns = preprocess()
    prep_ms = 1000*(perf_counter()-t0)
    info = dict(landmarks=landmarks, prep_ms=prep_ms,
                distance_bytes=sum(len(col)*col.itemsize for col in columns))
    print(info, flush=True)
    (out/'landmarks.json').write_text(json.dumps(info,indent=2))

    map_data()
    methods = {'UCS':b.ucs_search, 'A*':ast.a_star_search, 'IDA*':b.ida_star_search,
               'zero':zero, 'cache':cache, 'indexed':index, 'ALT':alt, 'hybrid':hybrid}
    rng = random.Random(3160)
    starts = rng.sample(sorted(roads),24)
    profiles = b.REAL_CASES[:2]+[('short',100000,3,0.8)]
    rows = []
    for node in starts:
        for case,budget,rating,cap in profiles:
            g,xy,local = ml.extract_subgraph(roads,coords,groups,coords[node],cap)
            g,a = b.prepare(g,xy,local,node,budget,rating,cap)
            ref = run(b.ucs_search,g,*a)
            for h in (make_bound(g,a[1]),hybrid_bound(g,a[1],xy)):
                assert all(h(u,None,xy)<=w+h(v,None,xy)+1e-9 for u in g for v,w in g[u])
                assert all(h(v,None,xy)==0 for v in a[1])
            times = {k:[] for k in methods}
            order = list(methods)
            for j in range(23):
                rng.shuffle(order)
                for k in order:
                    r = run(methods[k],g,*a)
                    assert r.status==ref.status, (node,case,k,r.status)
                    check(r,ref,g,a)
                    if j>=3:
                        times[k].append(r.elapsed_ms)
            for k,fn in methods.items():
                tr = Trace(g,a[0])
                r = run(fn,tr,*a)
                assert r.status==ref.status
                check(r,ref,g,a)
                rows.append([node,*coords[node],case,budget,rating,cap,len(a[1]),k,r.status.name,
                             r.route[2]*1000 if r.route else '', st.median(times[k]),tr.expanded,
                             ' '.join(map(str,times[k]))])
        print(node,len(rows),flush=True)
    assert len(rows)==576
    table('origins.csv',['node','lat','lon','case','budget','rating','cap_km','goals',
                         'algorithm','status','meters','ms','expanded','samples_ms'],rows)

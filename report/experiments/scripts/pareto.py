"""Offline destination trade-offs on the fixed profiles, before grouping venues."""
import csv
import json
import statistics as st
from pathlib import Path

import networkx as nx
from compare import ast, b, coords, groups, roads, table

def dominates(a, b):
    # Minimise metres, midpoint VND and negative rating, retaining exact ties.
    return a != b and all(x <= y for x, y in zip(a, b))

def frontier(costs):
    return {i for i, a in costs.items()
            if not any(dominates(b, a) for b in costs.values())}

assert frontier({1:(1,2,-4), 2:(2,1,-4), 3:(2,2,-3), 4:(1,2,-4)}) == {1,2,4}
data = json.loads((b.DATA/'restaurants.json').read_text(encoding='utf8'))
ids = {(r['lat'],r['lng'],r['name']):r['foody_id'] for r in data}
assert len(ids) == len(data) == sum(map(len, groups.values()))
graph = nx.Graph()
graph.add_weighted_edges_from((u,v,w) for u in roads for v,w in roads[u])
results = Path(__file__).resolve().parents[1]/'results'
with (results/'origins.csv').open() as f:
    queries = [r for r in csv.DictReader(f) if r['algorithm']=='UCS']
assert len(queries)==72
summary, records = [], []
for q in queries:
    node, cap = int(q['node']), float(q['cap_km'])
    dist = nx.single_source_dijkstra_path_length(graph,node,cutoff=cap+1e-9)
    costs, at = {}, {}
    for u in sorted(dist.keys() & groups.keys()):
        for r in groups[u]:
            if r['price']>int(q['budget']) or r['rating']<float(q['rating']):
                continue
            xy = r['lat'],r['lng']
            km = dist[u]+ast.haversine_distance(coords[u],xy)
            if km<=cap+1e-9:
                key = ids[(*xy,r['name'])]
                costs[key] = (1000*km, r['price'], -r['rating'])
                at[key] = u
    front = frontier(costs)
    assert bool(front)==bool(q['meters'])
    nearest = min(costs,key=costs.get,default=None)
    if nearest is not None:
        assert nearest in front and abs(costs[nearest][0]-float(q['meters']))<1e-6
    # Simulate the application's one-per-junction reduction on the same venues.
    keep = {}
    for key, (meters, price, neg_rating) in costs.items():
        rank = (meters,neg_rating,price,key)
        keep[at[key]] = min(rank,keep.get(at[key],rank))
    kept = {x[-1] for x in keep.values()}
    lost = front-kept
    assert all(any(dominates(costs[j],costs[i]) for j in front) for i in costs.keys()-front)
    pair = [node,q['case']]
    summary.append(pair+[len(costs),len(front),nearest,len(lost)])
    for i,(m,p,neg) in costs.items():
        records.append(pair+[i,at[i],m,p,-neg,int(i in front),int(i in kept)])
table('pareto.csv',['node','case','foody_id','junction','meters','price','rating','front','kept'],records)
table('pareto_summary.csv',['node','case','feasible','front','nearest_id','lost'],summary)
sizes = [r[3] for r in summary if r[3]]
print('Feasible, multiple, median, max, queries losing options:',len(sizes),
      sum(x>1 for x in sizes),st.median(sizes),max(sizes),sum(r[-1]>0 for r in summary))

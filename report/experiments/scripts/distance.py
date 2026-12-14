"""Paired single-goal searches to a near and a distant listing at each origin."""
from compare import b, ml, roads, coords, groups, ast, table, random, run, Trace, check, st

rng = random.Random(3160)
starts = rng.sample(sorted(roads),50)
g, args = b.prepare({u:list(v) for u,v in roads.items()},coords.copy(),groups,
                    starts[0],10**12,0,100)
_, goals, budget, rating, cap, points = args
rows = []
for node in starts:
    start=('start',node)
    g[start]=[(node,0.)]
    points[start]=coords[node]
    nearest=run(b.ucs_search,g,start,goals,budget,rating,cap,points).route.goal
    far=rng.choice([v for v in goals if ast.haversine_distance(points[v],coords[node])>=1.5])
    cases=[('nearest',nearest),('distant',far)]
    rng.shuffle(cases)
    for label,v in cases:
        graph=roads.copy()
        graph[start]=g[start]
        graph[v]=[]
        graph[v[1]]=g[v[1]]
        a=start,{v:goals[v]},budget,rating,cap,points
        ref=run(b.ucs_search,graph,*a)
        assert ref.route
        methods=[b.ucs_search,ast.a_star_search]
        samples={fn:[] for fn in methods}
        for j in range(23):
            rng.shuffle(methods)
            for fn in methods:
                r=run(fn,graph,*a)
                check(r,ref,graph,a)
                if j>=3:
                    samples[fn].append(r.elapsed_ms)
        row=[node,label,v[1],ref.route[2]*1000]
        for fn in [b.ucs_search,ast.a_star_search]:
            tr=Trace(graph,start)
            check(run(fn,tr,*a),ref,graph,a)
            row.extend([tr.expanded,st.median(samples[fn]),' '.join(map(str,samples[fn]))])
        row.append(row[5]/row[8])
        rows.append(row)
table('distance.csv',['node','case','goal_node','meters','ucs_exp','ucs_ms','ucs_samples',
                      'astar_exp','astar_ms','astar_samples','speedup'],rows)
summary=[]
for label in ('nearest','distant'):
    subset=[r for r in rows if r[1]==label]
    ratios=[r[-1] for r in subset]
    boot=sorted(st.median(rng.choices(ratios,k=len(subset))) for _ in range(5000))
    summary.append([label,*[st.median(r[j] for r in subset) for j in (3,4,5,7,8,10)],
                    boot[124],boot[4874],sum(v>1 for v in ratios)])
    print(summary[-1])
table('distance_summary.csv',['case','meters','ucs_exp','ucs_ms','astar_exp','astar_ms',
                              'speedup','lo','hi','wins'],summary)

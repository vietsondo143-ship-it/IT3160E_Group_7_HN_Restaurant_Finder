"""ALT sensitivity, clustered Pareto interval and an offline selection rule."""
from pathlib import Path
import landmarks as lm
from compare import ast, b, check, coords, csv, groups, ml, random, roads, run, st, table, Trace
from time import perf_counter

def read(name):
    with (Path(__file__).resolve().parents[1]/'results'/name).open() as f:
        return list(csv.DictReader(f))

def choose(start, goals, points):
    if len(goals)==1 and ast.haversine_distance(points[start],points[next(iter(goals))])>=1.5:
        return 'A*'
    return 'UCS'

profiles=read('pareto_summary.csv')
clusters=[]
for node in sorted({r['node'] for r in profiles}):
    subset=[r for r in profiles if r['node']==node]
    assert len(subset)==3
    clusters.append((sum(int(r['lost'])>0 for r in subset),sum(int(r['feasible'])>0 for r in subset)))
rng=random.Random(3160)
boot=[]
for _ in range(5000):
    lost,valid=zip(*rng.choices(clusters,k=len(clusters)))
    boot.append(sum(lost)/sum(valid))
q=st.quantiles(boot,n=40,method='inclusive')
table('interval.csv',['lost','valid','low','high'],[[sum(x for x,y in clusters),sum(y for x,y in clusters),q[0],q[-1]]])

sizes=[4,8,16]
build={k:[] for k in sizes}
arrays={}
for _ in range(5):
    rng.shuffle(sizes)
    for k in sizes:
        t=perf_counter()
        ids,lm.positions,cols=lm.preprocess(k)
        build[k].append(1000*(perf_counter()-t))
        arrays[k]=cols
        del cols
data=read('origins.csv')
rows=[]
policy=[]
for r in data:
    if r['algorithm']!='UCS':
        continue
    n=int(r['node'])
    cap=float(r['cap_km'])
    g,xy,local=ml.extract_subgraph(roads,coords,groups,coords[n],cap)
    g,a=b.prepare(g,xy,local,n,int(r['budget']),float(r['rating']),cap)
    ref=run(b.ucs_search,g,*a)
    assert ref.status.name==r['status']
    if ref.route:
        other=next(x for x in data if x['node']==r['node'] and x['case']==r['case'] and x['algorithm']=='A*')
        policy.append(['profile',n,r['case'],choose(a[0],a[1],a[-1]),r['ms'],other['ms']])
    times={k:[] for k in sizes}
    for j in range(23):
        rng.shuffle(sizes)
        for k in sizes:
            lm.columns=arrays[k]
            result=run(lm.alt,g,*a)
            assert result.status==ref.status
            check(result,ref,g,a)
            if j>=3:
                times[k].append(result.elapsed_ms)
    for k in sizes:
        lm.columns=arrays[k]
        tr=Trace(g,a[0])
        check(run(lm.alt,tr,*a),ref,g,a)
        rows.append([n,r['case'],k,r['status'],tr.expanded,st.median(times[k]),' '.join(map(str,times[k]))])
assert len(rows)==216
table('alt_sizes.csv',['node','case','k','status','expanded','ms','samples'],rows)
summary=[]
for k in sorted(sizes):
    part=[r for r in rows if r[2]==k and r[3]=='FOUND']
    summary.append([k,st.median(build[k]),sum(len(c)*c.itemsize for c in arrays[k]),st.median(r[4] for r in part),st.median(r[5] for r in part),' '.join(map(str,build[k]))])
table('alt_sizes_summary.csv',['k','build_ms','bytes','expanded','ms','build_samples'],summary)
_,args=b.prepare({u:list(v) for u,v in roads.items()},coords.copy(),groups,next(iter(roads)),10**12,0,100)
goals={v[1]:v for v in args[1]}
for row in read('distance.csv'):
    n=int(row['node'])
    v=goals[int(row['goal_node'])]
    policy.append([row['case'],n,row['case'],choose(n,[v],args[-1]),row['ucs_ms'],row['astar_ms']])
assert len(policy)==171
table('policy.csv',['set','node','case','choice','ucs_ms','astar_ms'],policy)
for label in ['profile','nearest','distant']:
    part=[r for r in policy if r[0]==label]
    print(label,len(part),sum(r[3]=='A*' for r in part),[st.median(float(r[i]) for r in part) for i in [4,5]],st.median(float(r[4 if r[3]=='UCS' else 5]) for r in part))

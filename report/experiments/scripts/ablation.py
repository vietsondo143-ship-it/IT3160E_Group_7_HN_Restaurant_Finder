"""Isolate IDA* changes on the four feasible HUST queries. No app files are edited."""
import gc
import inspect
import tracemalloc
from compare import b, run, check, table, Status, st

def variant(cache, prune, order):
    base = b.ida_star_search
    if cache and prune and not order:
        return base
    code = inspect.getsource(base)
    def change(old,new):
        nonlocal code
        assert code.count(old)==1, old
        code = code.replace(old,new)
    if not cache:
        start = code.index('        if node not in heuristic_cache:')
        end = code.index('    def search_with_bound', start)
        code = (code[:start] + '        return heuristic(node, eligible_restaurants, coordinates)\n\n'
                + code[end:])
    if not prune:
        change('best_g[node] = g','')
        change('tentative_g >= best_g.get(neighbor, math.inf)', 'neighbor in path')
        change('cutsoff[node] = f','cutsoff[node] = min(f, cutsoff.get(node, math.inf))')
        # A cutoff on a more expensive path must not erase a smaller pending bound.
        change('cutsoff.pop(node, None)','')
    if order:
        change('graph.get(node, ())','sorted(graph.get(node, ()), key=lambda e: e[1]+h(e[0]))')
    env = base.__globals__.copy()
    exec(code,env)
    return env[base.__name__]

class Reads(dict):
    def __init__(self,g,start):
        super().__init__(g)
        self.start = start
        self.passes = self.reads = self.repeats = 0
        self.seen = set()
    def get(self,node,default=None):
        if node==self.start:
            self.passes+=1
            self.seen.clear()
        self.reads+=1
        self.repeats+=node in self.seen
        self.seen.add(node)
        return super().get(node,default)

models = {'path':variant(False,False,False),'cache':variant(True,False,False),
          'best':variant(True,True,False),'ordered':variant(True,True,True)}
rows=[]
for case,g,a,_,km in b.real_scenarios():
    if km is None:
        continue
    ref=run(b.ucs_search,g,*a)
    for name,fn in models.items():
        samples=[]
        for _ in range(3):
            result=run(fn,g,*a)
            check(result,ref,g,a)
            samples.append(result.elapsed_ms)
            if result.status!=Status.FOUND:
                break
        row=[case,name,result.status.name,' '.join(map(str,samples))]
        if len(samples)==3 and result.status==Status.FOUND:
            trace=Reads(g,a[0])
            counted=run(fn,trace,*a)
            check(counted,ref,g,a)
            gc.collect()
            tracemalloc.start()
            measured=run(fn,g,*a)
            peak=tracemalloc.get_traced_memory()[1]/1024
            tracemalloc.stop()
            check(measured,ref,g,a)
            row.extend([result.route[2]*1000,st.median(samples),counted.status.name,
                        trace.passes,trace.reads,trace.repeats,measured.status.name,peak])
        print(row,flush=True)
        rows.append(row)
table('ablation.csv',['case','method','status','samples_ms','meters','median_ms','trace_status',
                      'passes','expanded','within_pass_repeats','memory_status','peak_KiB'],rows)

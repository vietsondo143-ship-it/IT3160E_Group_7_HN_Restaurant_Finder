"""Measure peak traced Python allocations for each feasible HUST query, independently of timing."""
import csv, gc, statistics, sys, tracemalloc
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from tests import benchmark as b
from Sourcecode.algorithms.routing import run_single_algorithm
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1] / 'results' / 'rerun'
out.mkdir(exist_ok=True,parents=True)
with (out/'memory.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['case','method','median_KiB','run1_bytes','run2_bytes','run3_bytes','run4_bytes','run5_bytes'])
    for name,graph,args,status,km in b.real_scenarios():
        if km is None:
            continue
        for label,fn in b.MODELS.items():
            run_single_algorithm(fn,graph,*args)
            peaks=[]
            for _ in range(5):
                gc.collect()
                tracemalloc.start()
                try:
                    result=run_single_algorithm(fn,graph,*args)
                    peaks.append(tracemalloc.get_traced_memory()[1])
                finally:
                    tracemalloc.stop()
                assert result.status==status and abs(result.route.distance_km-km)<1e-9
            print(name,label,statistics.median(peaks)/1024,peaks)
            w.writerow([name,label,statistics.median(peaks)/1024,*peaks])

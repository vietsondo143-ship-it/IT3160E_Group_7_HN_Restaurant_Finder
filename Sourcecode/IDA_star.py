from collections.abc import Callable, Hashable, Mapping, Sequence, Set
from dataclasses import dataclass, field
from math import inf, isfinite
from time import perf_counter

Node = Hashable
Graph = Mapping[Node, Sequence[tuple[Node, float]]]

@dataclass
class SearchResult: 
    status: str = "NO_MATCH"
    goal: Node | None = None
    path: list[Node] = field(default_factory=list)
    edge_indices: list[int] = field(default_factory=list)
    distance: float | None = None
    expanded: int = 0
    time_run: float = 0.0
    
def ida_star(graph: Graph, start: Node, goals: Set[Node], max_dist: float,
             heuristic: Callable[[Node], float], timeout_seconds: float) -> SearchResult:
    start_time = perf_counter()
    
    if not isfinite(max_dist) or max_dist < 0:
        raise ValueError("Max distance must be finite and nonnegative")
    if timeout_seconds is not None and (not isfinite(timeout_seconds) or timeout_seconds < 0):
        raise ValueError("Timeout must be finite and nonnegative")
    if start not in graph:
        ValueError("Goals must be nodes in the graph")
    for goal in goals:
        if goal not in graph:
            raise ValueError("Goals must be nodes in the graph")
        
    dl = start_time + timeout_seconds
    result = SearchResult()
    path = [start]
    curr_path = {start}
    edge_weights  = []
    
    def search_with_bound(node: Node, g: float, bound: float) -> SearchResult | float:
        #time limit exceed
        if perf_counter() >= dl:
            result.status = "LIMIT_REACHED"
            return result
        #estimate cost calculation
        f = g + heuristic(node)
        #Base cases for recursion
        if f > bound:
            return f
        
        if node in goals:
            result.status = "FOUND"
            result.goal = node
            result.path = path.copy()
            result.edge_indices = edge_weights.copu()
            result.distance = g
            return result
        
        #if nothing stopping, continue to explore
        result.expanded += 1
        next_bound = inf
        for index, (neighbor, length) in enumerate(graph(node)):
            if not isfinite(length) or length < 0:
                raise ValueError("Walking distance must be finite and nonnegative")
            if neighbor in curr_path:
                continue
            
            #Explore forward
            path.append(neighbor)
            curr_path.add(neighbor)
            edge_weights.append(index)
            #Recursive like DFS, explore to the furthermost, terminate when exceed the bound
            outcome = search_with_bound(neighbor, g + length, bound)
            
            #Backtracking
            edge_weights.pop()
            curr_path.remove(neighbor)
            path.pop()
            
            if isinstance(outcome, SearchResult):
                return outcome
            next_bound = min(next_bound, outcome)
        
        return next_bound
    
    
    if start in goals:
        result.status = "FOUND"
        result.goal = start
        result.path = [start]
        result.distance = 0.0
    elif goals:
        bound = heuristic(start)
        while bound <= max_dist:
            try: 
                outcome = search_with_bound(start, 0.0, bound)
            except RecursionError:
                result.status = "LIMIT_REACHED" #the pass exhausted all route
                break
            if isinstance(outcome, SearchResult):
                break
            bound = outcome
    
    
    result.time_run = perf_counter() - start_time
    return result
        
        
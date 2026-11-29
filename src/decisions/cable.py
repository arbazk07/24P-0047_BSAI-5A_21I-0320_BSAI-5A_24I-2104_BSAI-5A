"""Minimum spanning forest by Kruskal and Prim baseline."""

import heapq


def kruskal(node_count, roads, weight_key="cable"):
    parent = list(range(node_count)); rank = [0] * node_count
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    selected, total = [], 0
    for road in sorted(roads, key=lambda x: (x[weight_key], x["road_no"])):
        u, v = road["u"], road["v"]
        if not (0 <= u < node_count and 0 <= v < node_count) or u == v or road[weight_key] < 0:
            raise ValueError("Invalid cable edge")
        a, b = find(u), find(v)
        if a == b:
            continue
        if rank[a] < rank[b]: a, b = b, a
        parent[b] = a
        if rank[a] == rank[b]: rank[a] += 1
        selected.append(road["road_no"]); total += road[weight_key]
    components = len({find(i) for i in range(node_count)})
    return {"cost": total, "road_nos": selected, "components": components, "connected": components <= 1}


def prim(node_count, roads, weight_key="cable"):
    graph = [[] for _ in range(node_count)]
    for edge in roads:
        u,v,w=edge["u"],edge["v"],edge[weight_key]
        graph[u].append((w,edge["road_no"],v)); graph[v].append((w,edge["road_no"],u))
    visited, chosen, total = set(), [], 0
    for start in range(node_count):
        if start in visited: continue
        visited.add(start); heap=[]
        for edge in graph[start]: heapq.heappush(heap,(*edge,start))
        while heap:
            weight, road_no, node, _parent=heapq.heappop(heap)
            if node in visited: continue
            visited.add(node); chosen.append(road_no); total+=weight
            for edge in graph[node]:
                if edge[2] not in visited: heapq.heappush(heap,(*edge,node))
    components = 0
    reached=set()
    for start in range(node_count):
        if start in reached: continue
        components+=1; stack=[start]; reached.add(start)
        while stack:
            for _,_,v in graph[stack.pop()]:
                if v not in reached: reached.add(v); stack.append(v)
    return {"cost":total,"road_nos":chosen,"components":components,"connected":components<=1}


"""Hilfen der Tests: ein vom Kern unabhängiger Rechenweg (Bellman-Ford statt Dijkstra mit Halde, Aufzählung in reinem Python, Edmonds-Karp)."""

import itertools

INF = 10**9


def bf_length(net, blocked=(), delay=None):
    """Länge des kürzesten s-t-Weges per Bellman-Ford über die Bogenliste (kein Dijkstra, keine Halde); blocked = entfernte Straßen,
    delay = (Menge, Zuschlag): Straßen der Menge kosten Zuschlag mehr statt zu fehlen."""
    dist = [INF] * net.N
    dist[net.s] = 0
    for _ in range(net.N + 1):
        changed = False
        for (u, v, c, e) in net.arcs:
            if e >= 0 and e in blocked:
                continue
            cc = c + (delay[1] if (delay is not None and e >= 0 and e in delay[0]) else 0)
            if dist[u] < INF and dist[u] + cc < dist[v]:
                dist[v] = dist[u] + cc
                changed = True
        if not changed:
            break
    return dist[net.t]


def brute_opt(net, k):
    """Wahrheit nach Definition: alle Mengen von höchstens k Straßen, Länge des kürzesten Weges je Menge. (Optimum, Menge der optimalen Mengen, Wert je Menge)."""
    vals = {}
    for kk in range(k + 1):
        for X in itertools.combinations(range(net.E), kk):
            vals[frozenset(X)] = bf_length(net, set(X))
    best = max(vals.values())
    return best, {X for X, v in vals.items() if v == best}, vals


def count_shortest_by_paths(paths, blocked):
    """Zahl der kürzesten s-t-Wege nach dem Sperren, aus der Liste aller einfachen Wege [(Länge, Straßen)] (Definition: einfacher Weg, kürzester seiner Menge)."""
    ok = [length for length, edges in paths if not (set(edges) & set(blocked))]
    if not ok:
        return 0
    return sum(1 for length in ok if length == min(ok))


def ek_flow(n, arcs, caps, removed=()):
    """Edmonds-Karp auf einer Bogenliste (Quelle 0, Senke n - 1): Gegenprobe zu scipy.maximum_flow."""
    cap = [0 if i in removed else int(c) for i, c in enumerate(caps)]
    adj = [[] for _ in range(n)]
    for i, (u, v) in enumerate(arcs):
        adj[u].append(("f", i))
        adj[v].append(("b", i))
    flow = [0] * len(arcs)
    total = 0
    while True:
        prev = {0: None}
        queue = [0]
        for u in queue:
            for (kind, i) in adj[u]:
                a, b = arcs[i]
                if kind == "f" and cap[i] - flow[i] > 0 and b not in prev:
                    prev[b] = (u, kind, i)
                    queue.append(b)
                if kind == "b" and flow[i] > 0 and a not in prev:
                    prev[a] = (u, kind, i)
                    queue.append(a)
        if n - 1 not in prev:
            return total
        v, bott = n - 1, INF
        while prev[v] is not None:
            u, kind, i = prev[v]
            bott = min(bott, cap[i] - flow[i] if kind == "f" else flow[i])
            v = u
        v = n - 1
        while prev[v] is not None:
            u, kind, i = prev[v]
            flow[i] += bott if kind == "f" else -bott
            v = u
        total += bott

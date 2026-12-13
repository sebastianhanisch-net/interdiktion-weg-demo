"""Straßennetze (erfundene Daten) und kürzeste Wege: Netzerzeuger, Dijkstra, Kantenzusammenhang.

Ein Netz ist ungerichtet; eine Straße e = (u, v, c) hat Kosten c in Minuten und kann gesperrt werden. Dazu kommen Zubringerbögen (a, b) mit Kosten 0,
die nicht gesperrt werden können (Super-Quelle und Super-Senke: das Depot-Gelände und das Kundengebiet). Gesperrt wird immer durch Entfernen.

Netzfamilien dieser Demo (jede mit Kantenzahl und Kostenspannweite; Zahlen anderer Demos der Linie dürfen nicht mit diesen verglichen werden):
  Gitter g x g   2g(g-1) Straßen, Kosten 1 bis cmax; Zubringer: Quelle links, Senke rechts (oder Eck-Terminals ohne Zubringer)
  Hub-Netz       22 Straßen: 4 Hubs untereinander (6 Straßen, Kosten 1 bis max(1, cmax // 3)), 8 Terminals mit je 2 Zufahrten (16 Straßen, Kosten 1 bis cmax)
  Zufallsnetz    12 Knoten, 30 Straßen, Kosten 1 bis cmax; Quelle und Senke so gewählt, dass der Zusammenhang möglichst groß ist
  Depot-Netz     7 Straßen von Hand (Handbeispiel)
"""

import heapq

import numpy as np
from scipy.sparse import csr_matrix

from idw_rng import SplitMix64

INF = 10**9
FAMILIES = ("Gitter", "Hub-Netz", "Zufallsnetz", "Depot-Netz")


class Net:
    def __init__(self, N, edges, s, t, sup=(), name="", pos=None):
        self.N, self.edges, self.s, self.t, self.sup, self.name = N, [tuple(e) for e in edges], s, t, [tuple(p) for p in sup], name
        self.E = len(self.edges)
        self.pos = pos or {}
        self.arcs = []
        for e, (u, v, c) in enumerate(self.edges):
            self.arcs.append((u, v, c, e))
            self.arcs.append((v, u, c, e))
        for (a, b) in self.sup:
            self.arcs.append((a, b, 0, -1))
        self.adj = [[] for _ in range(N)]
        for (u, v, c, e) in self.arcs:
            self.adj[u].append((v, c, e))

    def total_cost(self):
        return sum(c for (_, _, c) in self.edges)


def grid_net(g, seed, cmax=9, terminals="super"):
    """Gitter g x g (Zeilen i, Spalten j, Knoten i*g + j). terminals = "super": Quelle links und Senke rechts über Zubringer (Zusammenhang g);
    "ecken": Quelle oben links, Senke unten rechts, kein Zubringer (Zusammenhang 2)."""
    r = SplitMix64(seed)
    edges = []
    for i in range(g):
        for j in range(g):
            if j + 1 < g:
                edges.append((i * g + j, i * g + j + 1, 1 + r.below(cmax)))
            if i + 1 < g:
                edges.append((i * g + j, (i + 1) * g + j, 1 + r.below(cmax)))
    pos = {i * g + j: (float(j), float(-i)) for i in range(g) for j in range(g)}
    if terminals == "ecken":
        return Net(g * g, edges, 0, g * g - 1, [], f"Gitter {g}x{g} (Eck-Terminals)", pos)
    s, t = g * g, g * g + 1
    sup = [(s, i * g) for i in range(g)] + [(i * g + g - 1, t) for i in range(g)]
    pos[s], pos[t] = (-1.2, -(g - 1) / 2), (g - 1 + 1.2, -(g - 1) / 2)
    return Net(g * g + 2, edges, s, t, sup, f"Gitter {g}x{g}", pos)


def edge_conn(net, s=None, t=None):
    """Kantenzusammenhang zwischen s und t: kleinste Zahl von Straßen, deren Entfernen s und t trennt (Zubringer zählen nicht, sie sind nicht sperrbar)."""
    from scipy.sparse.csgraph import maximum_flow

    s = net.s if s is None else s
    t = net.t if t is None else t
    cap = np.zeros((net.N, net.N), dtype=np.int32)
    for (u, v, c) in net.edges:
        cap[u, v] += 1
        cap[v, u] += 1
    for (a, b) in net.sup:
        cap[a, b] += 1000
    return int(maximum_flow(csr_matrix(cap), s, t).flow_value)


def random_net(n, m, seed, want, cmax=9):
    """Zufallsnetz mit n Knoten und m Straßen (zusammenhängend). Quelle und Senke: das erste von höchstens 40 Paaren mit Zusammenhang >= want, sonst das beste."""
    r = SplitMix64(seed)
    nodes = list(range(n))
    r.shuffle(nodes)
    es = set()
    for i in range(1, n):
        a, b = nodes[i], nodes[r.below(i)]
        es.add((min(a, b), max(a, b)))
    while len(es) < m:
        a, b = r.below(n), r.below(n)
        if a != b:
            es.add((min(a, b), max(a, b)))
    edges = [(a, b, 1 + r.below(cmax)) for (a, b) in sorted(es)]
    base = Net(n, edges, 0, 1)
    best, pairs = None, []
    for _ in range(40):
        a, b = r.below(n), r.below(n)
        if a != b:
            lam = edge_conn(base, a, b)
            pairs.append((lam, a, b))
            if lam >= want:
                best = (lam, a, b)
                break
    if best is None:
        best = max(pairs)
    pos = {v: (float(np.cos(2 * np.pi * v / n)), float(np.sin(2 * np.pi * v / n))) for v in range(n)}
    return Net(n, edges, best[1], best[2], [], f"Zufallsnetz {n} Knoten, {m} Straßen", pos)


def hub_net(seed, cmax=9, hubs=4, terms=8):
    """Hub-Netz: `hubs` Hubs vollständig verbunden, `terms` Terminals mit je zwei Zufahrten zu verschiedenen Hubs; hubs*(hubs-1)/2 + 2*terms Straßen (22)."""
    r = SplitMix64(seed)
    edges = []
    for a in range(hubs):
        for b in range(a + 1, hubs):
            edges.append((a, b, 1 + r.below(max(1, cmax // 3))))
    for k in range(terms):
        tn = hubs + k
        h1 = r.below(hubs)
        h2 = (h1 + 1 + r.below(hubs - 1)) % hubs
        for h in (h1, h2):
            edges.append((tn, h, 1 + r.below(cmax)))
    N = hubs + terms
    s, t = N, N + 1
    half = terms // 2
    sup = [(s, hubs + k) for k in range(half)] + [(hubs + k, t) for k in range(half, terms)]
    pos = {}
    for h in range(hubs):
        ang = 2 * np.pi * h / hubs + np.pi / 4
        pos[h] = (0.8 * float(np.cos(ang)), 0.8 * float(np.sin(ang)))
    for k in range(terms):
        ang = 2 * np.pi * (k + 0.5) / terms
        pos[hubs + k] = (2.0 * float(np.cos(ang)), 2.0 * float(np.sin(ang)))
    pos[s], pos[t] = (-3.4, 0.0), (3.4, 0.0)
    return Net(N + 2, edges, s, t, sup, "Hub-Netz (22 Straßen)", pos)


def depot_net():
    """Handbeispiel: s, a, b, c, t mit sieben Straßen sa 2, at 2, sb 3, bt 3, sc 4, ct 4, ab 1 (Knoten s=0, a=1, b=2, c=3, t=4; Straßen e0 bis e6)."""
    edges = [(0, 1, 2), (1, 4, 2), (0, 2, 3), (2, 4, 3), (0, 3, 4), (3, 4, 4), (1, 2, 1)]
    pos = {0: (0.0, 0.0), 1: (1.0, 1.0), 2: (1.0, 0.0), 3: (1.0, -1.0), 4: (2.0, 0.0)}
    return Net(5, edges, 0, 4, [], "Depot-Netz (7 Straßen)", pos)


def make_net(family, seed, size=5, cmax=9, k=1, terminals="super"):
    """Netz einer Familie; `k` nur für das Zufallsnetz (Wunsch-Zusammenhang k + 1)."""
    if family == "Gitter":
        return grid_net(size, seed, cmax, terminals)
    if family == "Hub-Netz":
        return hub_net(seed, cmax)
    if family == "Zufallsnetz":
        return random_net(12, 30, seed, k + 1, cmax)
    if family == "Depot-Netz":
        return depot_net()
    raise ValueError(family)


def dijkstra(net, blocked=frozenset(), src=None):
    """Abstände von src (Standard: Quelle) zu allen Knoten; blocked = Menge gesperrter Straßen (Nummern). Unerreichbar: INF."""
    src = net.s if src is None else src
    dist = [INF] * net.N
    dist[src] = 0
    h = [(0, src)]
    while h:
        d, u = heapq.heappop(h)
        if d > dist[u]:
            continue
        for (v, c, e) in net.adj[u]:
            if e >= 0 and e in blocked:
                continue
            nd = d + c
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(h, (nd, v))
    return dist


def shortest_path(net, blocked=frozenset()):
    """(Länge, Straßen des kürzesten Weges) nach dem Sperren; Gleichstand: der zuerst gefundene (Reihenfolge der Nachbarlisten, hier fest). Unerreichbar: (INF, [])."""
    dist = [INF] * net.N
    pred = [None] * net.N
    dist[net.s] = 0
    h = [(0, net.s)]
    while h:
        d, u = heapq.heappop(h)
        if d > dist[u]:
            continue
        for (v, c, e) in net.adj[u]:
            if e >= 0 and e in blocked:
                continue
            nd = d + c
            if nd < dist[v]:
                dist[v] = nd
                pred[v] = (u, e)
                heapq.heappush(h, (nd, v))
    if dist[net.t] >= INF:
        return INF, []
    path, v = [], net.t
    while v != net.s:
        u, e = pred[v]
        if e >= 0:
            path.append(e)
        v = u
    path.reverse()
    return dist[net.t], path


def sp_length(net, blocked=frozenset()):
    return dijkstra(net, blocked)[net.t]


def max_k(net):
    """Größtes zulässiges Budget: Zusammenhang - 1 (ab k = Zusammenhang kann man trennen, der Wert wäre unendlich)."""
    return max(0, edge_conn(net) - 1)

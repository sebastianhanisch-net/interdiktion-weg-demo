"""Weg-Interdiktion exakt lösen: Aufzählung (Wahrheit), kantendisjunkte Wege (Schranke U), Dualisierung (ein MIP) und Zeilenerzeugung (Master + Dijkstra).

Aufgabe: Der Führer (Störung, Sperrung) entfernt höchstens k Straßen, der Folger fährt den kürzesten Weg von s nach t im Rest. Der Führer maximiert diese
Weglänge (max-min). Es gibt nur einen Wert (Nullsumme): optimistisch und pessimistisch fallen zusammen; Gleichstände betreffen nur Sperrmenge und Weg.
k muss kleiner als der Kantenzusammenhang sein (sonst trennt eine Menge s und t, der Wert wäre unendlich).

Einheiten (je eine Funktion): all_subsets, enum_dist_full, enum_optimum, count_shortest_paths, disjoint_paths, prepare, compact_model, master_solve,
row_generation, simple_paths. Gelöst wird mit scipy.optimize.milp (HiGHS), immer mit mip_rel_gap = 0; "Status 0" ist kein Beweis: jeder gelieferte Wert wird
mit Dijkstra auf der gelieferten Sperrmenge neu bestimmt (`value`), der Zielwert des Lösers steht getrennt (`solver_value`).
"""

import itertools
import time
from functools import lru_cache

import numpy as np

from idw_netz import INF, dijkstra, shortest_path

TOL = 1e-6          # Abbruchtoleranz der Zeilenerzeugung (Länge nach der Sperrung gegen Masterwert)
TIME_LIMIT = 30.0   # Sekunden je Löserlauf (Zeitlimit: Status 1)
MAX_ITERATIONS = 1000


# ---------------------------------------------------------------- Aufzählung (Wahrheit)

@lru_cache(maxsize=16)
def all_subsets(E, kmax):
    """Alle Sperrmengen mit höchstens kmax von E Straßen als Matrix (eine Zeile je Menge, aufgefüllt mit dem Wert E)."""
    rows = []
    for k in range(kmax + 1):
        for cb in itertools.combinations(range(E), k):
            rows.append(cb + (E,) * (kmax - k))
    arr = np.array(rows, dtype=np.int16).reshape(len(rows), kmax)
    arr.setflags(write=False)
    return arr


def enum_dist_full(net, subs):
    """Abstände aller Knoten von der Quelle für jede Sperrmenge (Zeile von subs): vektorisiertes Bellman-Ford über alle Mengen zugleich.
    Rückgabe (dist, blocked): dist (N, S) mit INF = unerreichbar, blocked (E + 1, S) Wahrheitsmatrix der gesperrten Straßen (Zeile E = Füllwert)."""
    S, E, N = len(subs), net.E, net.N
    blocked = np.zeros((E + 1, S), dtype=bool)
    blocked[subs.T.astype(np.int64), np.arange(S)[None, :]] = True
    dist = np.full((N, S), INF, dtype=np.int32)
    dist[net.s] = 0
    changed = True
    while changed:
        changed = False
        for (u, v, c, e) in net.arcs:
            cand = dist[u] + np.int32(c)
            if e >= 0:
                cand = np.where(blocked[e], INF, cand)
            cand = np.minimum(cand, INF)
            new = np.minimum(dist[v], cand)
            if (new != dist[v]).any():
                dist[v] = new
                changed = True
    return dist, blocked


def enum_optimum(net, k):
    """Wahrheit: Länge des kürzesten Weges für jede Sperrmenge mit höchstens k Straßen. Rückgabe dict: best (Optimum), values (je Menge), subs, n_sets,
    n_opt, opt_sets (Liste von Mengen als sortierte Tupel). Ab k = Zusammenhang ist best = INF (eine Menge trennt)."""
    subs = all_subsets(net.E, k)
    dist, blocked = enum_dist_full(net, subs)
    values = dist[net.t].copy()
    best = int(values.max())
    idx = np.flatnonzero(values == best)
    opt_sets = [tuple(int(e) for e in subs[i] if e < net.E) for i in idx]
    return dict(best=best, values=values, subs=subs, n_sets=len(subs), n_opt=len(idx), opt_idx=idx, opt_sets=opt_sets, dist=dist, blocked=blocked)


def count_shortest_paths(net, dist, blocked, idx=None):
    """Anzahl der kürzesten s-t-Wege (Bogenfolgen inklusive Zubringer) für die Mengen idx (Standard: alle) aus der Ausgabe von enum_dist_full.
    Zählung als Ganzzahl-Gerüst über straffe Bögen (dist[u] + c = dist[v]); mehrfach durchlaufen, bis sich nichts mehr ändert."""
    if idx is not None:
        dist, blocked = dist[:, idx], blocked[:, idx]
    S = dist.shape[1]
    cnt = np.zeros((net.N, S), dtype=np.int64)
    cnt[net.s] = 1
    tight = []
    for (u, v, c, e) in net.arcs:
        ok = (dist[u] < INF) & (dist[u] + np.int32(c) == dist[v])
        if e >= 0:
            ok &= ~blocked[e]
        tight.append((u, v, ok))
    for _ in range(net.N + 2):
        new = np.zeros_like(cnt)
        new[net.s] = 1
        for (u, v, ok) in tight:
            new[v] += np.where(ok, cnt[u], 0)
        if (new == cnt).all():
            break
        cnt = new
    return cnt[net.t].copy()


def simple_paths(net):
    """Alle einfachen s-t-Wege als (Länge, Straßen als sortiertes Tupel); nur für kleine Netze (Handbeispiel, Orakel)."""
    out = []

    def rec(u, seen, edges, length):
        if u == net.t:
            out.append((length, tuple(sorted(edges))))
            return
        for (v, c, e) in net.adj[u]:
            if v in seen:
                continue
            rec(v, seen | {v}, edges + ([e] if e >= 0 else []), length + c)

    rec(net.s, {net.s}, [], 0)
    return sorted(out)


# ---------------------------------------------------------------- Schranke U aus kantendisjunkten Wegen

def disjoint_paths(net, kk):
    """kk kantendisjunkte s-t-Wege kleinster Gesamtkosten (Min-Kosten-Fluss als LP). Rückgabe (Wege, Längen) oder None, wenn es keine kk solchen Wege gibt."""
    from scipy.optimize import linprog

    arcs = net.arcs
    A, N = len(arcs), net.N
    cost = np.array([c for (_, _, c, _) in arcs], float)
    Aeq = np.zeros((N, A))
    for a, (u, v, c, e) in enumerate(arcs):
        Aeq[u, a] += 1
        Aeq[v, a] -= 1
    beq = np.zeros(N)
    beq[net.s], beq[net.t] = kk, -kk
    Aub = np.zeros((net.E, A))
    for a, (u, v, c, e) in enumerate(arcs):
        if e >= 0:
            Aub[e, a] = 1
    res = linprog(cost, A_ub=Aub, b_ub=np.ones(net.E), A_eq=Aeq, b_eq=beq, bounds=[(0, None)] * A, method="highs-ds")
    if res.status != 0:
        return None
    fl = np.rint(res.x).astype(int)
    if np.abs(res.x - fl).max() > 1e-6:
        return None
    outs = [[] for _ in range(N)]
    for a, (u, v, c, e) in enumerate(arcs):
        for _ in range(fl[a]):
            outs[u].append(a)
    paths, lens = [], []
    for _ in range(kk):
        v, pe, length, guard = net.s, [], 0, 0
        while v != net.t and guard < 10 * N:
            a = outs[v].pop()
            _, v_, c, e = arcs[a]
            if e >= 0:
                pe.append(e)
            length += c
            v = v_
            guard += 1
        if v != net.t:
            return None
        paths.append(tuple(pe))
        lens.append(length)
    return paths, lens


def prepare(net, k):
    """Vorbereitung für D = U: (U, Wege, Abstände). U = Länge des längsten von k + 1 kantendisjunkten billigsten Wegen; jede Menge von k Straßen
    lässt einen dieser Wege unberührt, also ist U >= Optimum. None, wenn es keine k + 1 kantendisjunkten Wege gibt (k >= Zusammenhang)."""
    dp = disjoint_paths(net, k + 1)
    if dp is None:
        return None
    paths, lens = dp
    return max(lens), paths, dijkstra(net)


# ---------------------------------------------------------------- Löser-Hilfen

def _milp(cobj, A, hi, lb, ub, integ, time_limit, presolve=True, lo=None):
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import csr_matrix

    lo = -np.inf if lo is None else lo
    return milp(cobj, constraints=LinearConstraint(csr_matrix(A), lo, hi), bounds=Bounds(lb, ub), integrality=integ,
                options=dict(mip_rel_gap=0.0, time_limit=time_limit, disp=False, presolve=presolve))


def _result(net, status, res_x, solver_value, X_from, nodes, t, rows, extra=None):
    out = dict(status=int(status), time=t, nodes=int(nodes), rows=rows, solver_value=solver_value, X=None, value=None, proven=(status == 0))
    if res_x is not None and X_from is not None:
        out["X"] = X_from
        out["value"] = dijkstra(net, X_from)[net.t]
    if extra:
        out.update(extra)
    return out


# ---------------------------------------------------------------- Dualisierung: ein MIP

def compact_model(net, k, mode, U, dG=None, Dover=None, time_limit=TIME_LIMIT, integer=True, retry=True):
    """Dualisierung: max pi_t, pi_v - pi_u <= c + D x_e für jede Fahrtrichtung, Summe x <= k, pi_s = 0, x binär (x_e = 1: Straße gesperrt).
    mode "Sum": D = Summe aller Kosten (loses Big-M); "U": D = U; "De": D je Bogen = max(0, U - min(Abstand s-u, U) - c) mit Schranken Abstand <= pi_u <= U.
    Dover überschreibt D (Fehlerfinder). integer=False: LP-Relaxation (obere Schranke). Status 4 (numerisch) wird einmal ohne Presolve wiederholt;
    der erste Status steht in `status_first`. Rückgabe dict (status, solver_value, value = Dijkstra auf X, X, nodes, time, rows, status_first, proven)."""
    N, E = net.N, net.E
    nv = N + E
    D_sum = net.total_cost()
    dG = dijkstra(net) if dG is None else dG
    rows, hi = [], []
    for (u, v, c, e) in net.arcs:
        r = np.zeros(nv)
        r[v] += 1
        r[u] -= 1
        if e >= 0:
            d = D_sum if mode == "Sum" else (U if mode == "U" else max(0, U - min(dG[u], U) - c))
            if Dover is not None:
                d = Dover
            r[N + e] = -d
            hi.append(c)
        else:
            hi.append(0.0)
        rows.append(r)
    r = np.zeros(nv)
    r[N:] = 1
    rows.append(r)
    hi.append(k)
    cobj = np.zeros(nv)
    cobj[net.t] = -1.0
    lb = np.zeros(nv)
    ub = np.full(nv, np.inf)
    ub[net.s] = 0.0
    ub[net.t] = (D_sum if mode == "Sum" else U) if Dover is None else Dover
    if mode == "De":
        for u in range(N):
            if u != net.s:
                lb[u] = min(dG[u], U)
                ub[u] = min(ub[u], U)
    ub[N:] = 1.0
    integ = np.zeros(nv)
    if integer:
        integ[N:] = 1
    A = np.array(rows)
    t0 = time.perf_counter()
    res = _milp(cobj, A, hi, lb, ub, integ, time_limit)
    status_first = int(res.status)
    if res.status == 4 and retry:
        res = _milp(cobj, A, hi, lb, ub, integ, time_limit, presolve=False)
    t = time.perf_counter() - t0
    X = None
    if res.x is not None and integer:
        X = frozenset(int(i) for i in np.flatnonzero(np.rint(res.x[N:]) > 0.5))
    out = _result(net, res.status, res.x, (-res.fun if res.x is not None else None), X, getattr(res, "mip_node_count", 0) or 0, t, len(rows),
                  dict(status_first=status_first))
    if not integer and res.x is not None:
        out["lp_bound"] = -res.fun
    return out


# ---------------------------------------------------------------- Zeilenerzeugung: Master + Dijkstra

def master_solve(E, k, cuts, D, time_limit):
    """Master der Zeilenerzeugung: max z, z <= L + (D - L) x(P) mit L = min(L(P), D) für jeden erzeugten Weg P, Summe x <= k, 0 <= z <= D, x binär.
    Ohne das min wäre der Koeffizient bei L(P) > D (möglich bei Mehrfachschnitten und D = U) negativ und die Zeile schnitte zulässige Sperrungen ab.
    Rückgabe (res, z, X)."""
    nv = 1 + E
    rows = [np.r_[0, np.ones(E)]]
    hi = [k]
    for (P, L) in cuts:
        L = min(L, D)
        r = np.zeros(nv)
        r[0] = 1
        for e in P:
            r[1 + e] = -(D - L)
        rows.append(r)
        hi.append(L)
    cobj = np.zeros(nv)
    cobj[0] = -1.0
    ub = np.ones(nv)
    ub[0] = D
    integ = np.ones(nv)
    integ[0] = 0
    res = _milp(cobj, np.array(rows), hi, np.zeros(nv), ub, integ, time_limit)
    if res.status != 0 or res.x is None:
        return res, None, None
    return res, -res.fun, frozenset(int(i) for i in np.flatnonzero(np.rint(res.x[1:]) > 0.5))


def row_generation(net, k, D, start_paths=(), multi=True, time_limit=TIME_LIMIT, trace=None, prep_time=0.0):
    """Zeilenerzeugung (Row Generation): Master wählt die Sperrmenge X mit dem größten Wert z unter den bisher erzeugten Wegen, Dijkstra bestimmt den
    kürzesten Weg P nach der Sperrung; ist seine Länge gleich z, ist X optimal, sonst kommt P als neue Zeile dazu. multi: zusätzlich die kürzesten
    Wege nach der Sperrung jeder weiteren Straße von P (Mehrfachschnitte). start_paths: Startwege (k + 1 kantendisjunkte). trace: Liste, in die je Runde
    (X, z, Länge nach der Sperrung, Weg) geschrieben wird. Rückgabe wie compact_model; `iters` = Löser-Aufrufe (Master), `rows` = Zeilen des letzten Masters."""
    E = net.E
    cuts, seen = [], set()

    def add(path, length):
        key = tuple(sorted(path))
        if key in seen:
            return
        seen.add(key)
        cuts.append((tuple(path), length))

    t0 = time.perf_counter()
    for P in start_paths:
        add(P, sum(net.edges[e][2] for e in P))
    nodes, iters, status, best, solver_value = 0, 0, 0, None, None
    while True:
        iters += 1
        left = time_limit - (time.perf_counter() - t0)
        if left <= 0 or iters > MAX_ITERATIONS:
            status = 1
            break
        res, z, X = master_solve(E, k, cuts, D, left)
        nodes += getattr(res, "mip_node_count", 0) or 0
        if res.status != 0 or X is None:
            status = int(res.status)
            break
        v, P = shortest_path(net, X)
        best, solver_value = X, z
        if trace is not None:
            trace.append(dict(X=tuple(sorted(X)), z=z, v=v, path=tuple(P)))
        if v >= z - TOL:
            break
        add(P, v)
        if multi:
            for e in P:
                if e not in X:
                    v2, P2 = shortest_path(net, X | {e})
                    if v2 < INF:
                        add(P2, v2)
    t = time.perf_counter() - t0
    out = dict(status=int(status), time=t, nodes=int(nodes), rows=len(cuts) + 1, iters=iters, solver_value=solver_value, X=None, value=None,
               proven=(status == 0), cuts=len(cuts))
    if best is not None and status == 0:
        out["X"] = best
        out["value"] = dijkstra(net, best)[net.t]
    return out

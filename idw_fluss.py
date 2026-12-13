"""Reiter Max-Fluss: Max-Fluss-Interdiktion (Angreifer minimiert den größten Fluss, min-max) im kleinen gerichteten Netz.

Der Führer (Störung) setzt höchstens k Bögen auf Kapazität 0, der Folger schickt den größten Fluss durch den Rest; der Führer minimiert diesen Fluss.
Drei Rechenwege liefern denselben Wert und prüfen sich gegenseitig: Aufzählung aller k-Mengen von Bögen (Fluss je Menge mit scipy), Schnittformel
(Minimum über alle s-t-Schnitte C von Kapazität(C) minus Summe der k größten Kapazitäten in C) und das Wood-MIP (ein Minimierungsproblem).
Frage des Reiters: Liegt der beste Angriff immer in einem Schnitt kleinster Kapazität? Er liegt immer in *einem* Schnitt (Schnittformel), aber nicht immer
in einem kleinsten.

Netzfamilie: gerichtetes Zufallsnetz mit 8 Knoten und 20 Bögen, Quelle 0, Senke 7, Kapazitäten alle 1 (Einheit) oder 1 bis 10 (Kapazität 1 bis 10).
"""

import itertools

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow

from idw_rng import SplitMix64

N_NODES, N_ARCS = 8, 20


def make_flow_net(n, m, rng, capmax):
    """Gerichtetes Zufallsnetz: ein Weg 0 -> ... -> n-1 über 1 bis 4 innere Knoten, je 3 weitere Bögen aus der Quelle und in die Senke, Rest zufällig
    (keine Bögen in die Quelle oder aus der Senke, keine Parallelbögen). Kapazität 1 (capmax = 1) oder 1 bis capmax."""
    arcs = set()
    mid = list(range(1, n - 1))
    rng.shuffle(mid)
    plen = 1 + rng.below(min(4, n - 2))
    pth = [0] + mid[:plen] + [n - 1]
    for a, b in zip(pth, pth[1:]):
        arcs.add((a, b))
    cand = list(range(1, n))
    rng.shuffle(cand)
    for v in cand[:3]:
        arcs.add((0, v))
    cand = list(range(0, n - 1))
    rng.shuffle(cand)
    for u in cand[:3]:
        arcs.add((u, n - 1))
    guard = 0
    while len(arcs) < m and guard < 10000:
        guard += 1
        u, v = rng.below(n), rng.below(n)
        if u == v or v == 0 or u == n - 1:
            continue
        arcs.add((u, v))
    arcs = sorted(arcs)
    caps = [1 if capmax == 1 else 1 + rng.below(capmax) for _ in arcs]
    return arcs, caps


class FlowNet:
    """Netz mit Kapazitäten; value(removed) = größter Fluss nach dem Entfernen der Bögen `removed` (scipy, Dinic)."""

    def __init__(self, n, arcs, caps):
        self.n, self.arcs = n, list(arcs)
        self.caps = np.array(caps, dtype=np.int32)
        rows = np.array([a for a, _ in arcs], dtype=np.int32)
        cols = np.array([b for _, b in arcs], dtype=np.int32)
        self.g = csr_matrix((self.caps.copy(), (rows, cols)), shape=(n, n), dtype=np.int32)
        assert np.array_equal(self.g.indices, cols), "Bögen müssen nach (u, v) sortiert und ohne Parallelbögen sein"

    def value(self, removed=()):
        d = self.caps.copy()
        for e in removed:
            d[e] = 0
        self.g.data[:] = d
        return int(maximum_flow(self.g, 0, self.n - 1).flow_value)


def build_flow_net(index, capmax, base):
    """Das index-te Netz einer Messreihe mit Zufalls-Seed base + index."""
    arcs, caps = make_flow_net(N_NODES, N_ARCS, SplitMix64(base + index), capmax)
    return FlowNet(N_NODES, arcs, caps)


def all_cuts(n, arcs, caps):
    """Alle verschiedenen s-t-Schnitte (Menge der Bögen von S nach V ohne S, S enthält die Quelle, nicht die Senke) mit ihrer Kapazität: [(Kapazität, Bogenmenge)]."""
    inner = list(range(1, n - 1))
    seen = {}
    for mask in range(1 << len(inner)):
        S = {0} | {inner[i] for i in range(len(inner)) if mask >> i & 1}
        cut = frozenset(i for i, (u, v) in enumerate(arcs) if u in S and v not in S)
        seen[cut] = sum(int(caps[i]) for i in cut)
    return [(c, s) for s, c in seen.items()]


def cut_formula(cuts, caps, k):
    """Schnittformel: kleinster Fluss nach dem besten Angriff = Minimum über alle Schnitte von Kapazität - Summe der k größten Kapazitäten im Schnitt."""
    return min(c - sum(sorted((int(caps[i]) for i in s), reverse=True)[:k]) for c, s in cuts)


def wood_mip(n, arcs, caps, k):
    """Wood-MIP: min Summe cap_e gamma_e mit gamma_e >= p_u - p_v - x_e, p_s = 1, p_t = 0, Summe x <= k, x binär. Rückgabe (Status, Wert oder None)."""
    from scipy.optimize import Bounds, LinearConstraint, milp

    m = len(arcs)
    nv = n + 2 * m
    rows, lo = [], []
    for e, (u, v) in enumerate(arcs):
        r = np.zeros(nv)
        r[n + e] = 1
        r[u] -= 1
        r[v] += 1
        r[n + m + e] = 1
        rows.append(r)
        lo.append(0.0)
    r = np.zeros(nv)
    r[n + m:] = 1
    rows.append(r)
    lo.append(-np.inf)
    hi = [np.inf] * m + [k]
    cobj = np.zeros(nv)
    cobj[n:n + m] = np.array(caps, float)
    lb = np.zeros(nv)
    ub = np.ones(nv)
    ub[n:n + m] = np.inf
    lb[0] = ub[0] = 1.0
    lb[n - 1] = ub[n - 1] = 0.0
    integ = np.zeros(nv)
    integ[n + m:] = 1
    res = milp(cobj, constraints=LinearConstraint(csr_matrix(np.array(rows)), lo, hi), bounds=Bounds(lb, ub), integrality=integ,
               options=dict(mip_rel_gap=0.0, disp=False))
    return int(res.status), (float(res.fun) if res.status == 0 else None)


def enum_attack(fnet, k):
    """Aufzählung aller k-Mengen von Bögen: (kleinster Fluss, Zahl der Mengen mit diesem Fluss)."""
    best, nopt = None, 0
    for X in itertools.combinations(range(len(fnet.arcs)), k):
        v = fnet.value(X)
        if best is None or v < best:
            best, nopt = v, 1
        elif v == best:
            nopt += 1
    return best, nopt


def best_in_min_cuts(fnet, cuts, f0, k):
    """Bester Angriff, der nur Bögen *eines Schnittes kleinster Kapazität* des unversehrten Netzes verwendet (höchstens k Bögen daraus)."""
    va = None
    for c, s in cuts:
        if c != f0:
            continue
        for X in itertools.combinations(sorted(s), min(k, len(s))):
            v = fnet.value(X)
            if va is None or v < va:
                va = v
    return va


def analyse_net(fnet, ks=(1, 2, 3, 4), with_mip=True, with_enum=True):
    """Alle Größen einer Instanz: F0 (Fluss ohne Angriff), kc (kleinste Bogenzahl eines Schnittes), je k: Optimum (Aufzählung oder Formel), Formelwert,
    MIP-Wert, VA (bester Angriff in einem Min-Kapazitäts-Schnitt), A = (VA == Optimum). Rückgabe dict."""
    f0 = fnet.value()
    cuts = all_cuts(fnet.n, fnet.arcs, fnet.caps)
    out = dict(F0=f0, cut_min=min(c for c, _ in cuts), kc=min(len(s) for _, s in cuts), n_mincuts=sum(1 for c, _ in cuts if c == f0), k={})
    for k in ks:
        row = {}
        row["formula"] = cut_formula(cuts, fnet.caps, k)
        if with_enum:
            row["best"], row["n_opt"] = enum_attack(fnet, k)
        else:
            row["best"], row["n_opt"] = row["formula"], None
        if with_mip:
            st, vm = wood_mip(fnet.n, fnet.arcs, fnet.caps, k)
            row["mip_status"], row["mip"] = st, vm
        row["VA"] = best_in_min_cuts(fnet, cuts, f0, k)
        row["A"] = int(row["VA"] == row["best"])
        out["k"][k] = row
    return out

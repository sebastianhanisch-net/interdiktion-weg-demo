"""Kern gegen Handrechnung am Depot-Netz (7 Straßen, drei Routen) und Einheit für Einheit (DEMO-PLAYBOOK §1b)."""

import itertools
from math import comb

import pytest
from helpers import bf_length, brute_opt

import idw_algorithm as A
import idw_netz as Z

INF = Z.INF


def test_fuenf_einfache_wege_mit_den_laengen_4_6_6_6_8(depot):
    paths = A.simple_paths(depot)
    assert [length for length, _ in paths] == [4, 6, 6, 6, 8]
    assert {p for _, p in paths} == {(0, 1), (2, 3), (4, 5), (0, 3, 6), (1, 2, 6)}  # A, B, C, A-b-B, B-a-A


def test_kantenzusammenhang_ist_3_und_max_k_ist_2(depot):
    assert all(bf_length(depot, set(X)) < INF for X in itertools.combinations(range(7), 2))
    assert bf_length(depot, {0, 2, 4}) >= INF  # e0, e2, e4 trennen s von t
    assert Z.edge_conn(depot) == 3 and Z.max_k(depot) == 2


def test_aufzaehlung_optimum_4_6_8_und_die_optimalen_mengen(depot):
    best = {k: A.enum_optimum(depot, k) for k in (0, 1, 2)}
    assert [best[k]["best"] for k in (0, 1, 2)] == [4, 6, 8]
    assert set(best[1]["opt_sets"]) == {(0,), (1,)}
    assert set(best[2]["opt_sets"]) == {(0, 2), (1, 3)}
    assert [best[k]["n_sets"] for k in (0, 1, 2)] == [1, 8, 29] and best[2]["n_sets"] == sum(comb(7, i) for i in range(3))


def test_nach_dem_sperren_von_e0_gibt_es_zwei_gleich_kurze_wege_mit_demselben_wert(depot):
    after = [p for length, p in A.simple_paths(depot) if length == 6 and 0 not in p]
    assert sorted(after) == [(1, 2, 6), (2, 3)]
    # Nullsumme: der Wert 6 hängt nicht daran, welchen der beiden der Folger nimmt
    assert Z.sp_length(depot, frozenset({0})) == 6


def test_jede_straße_e2_bis_e6_laesst_bei_k_1_den_weg_a_frei(depot):
    assert all(Z.sp_length(depot, frozenset({e})) == 4 for e in range(2, 7))


def test_schranke_u_ist_6_und_8_und_d_lose_ist_19(depot):
    assert A.prepare(depot, 1)[0] == 6 and A.prepare(depot, 2)[0] == 8
    paths, lens = A.disjoint_paths(depot, 3)
    assert sorted(lens) == [4, 6, 8] and sorted(paths) == [(0, 1), (2, 3), (4, 5)]
    assert depot.total_cost() == 19


def test_u_ist_eine_gueltige_obere_schranke_fuer_jedes_optimum(depot):
    for k in (1, 2):
        assert A.enum_optimum(depot, k)["best"] <= A.prepare(depot, k)[0]


def test_ab_k_gleich_zusammenhang_gibt_es_keine_k_plus_1_kantendisjunkten_wege(depot):
    assert A.prepare(depot, 3) is None
    assert A.enum_optimum(depot, 3)["best"] >= INF  # {e0, e2, e4} trennt


@pytest.mark.parametrize("D", [8, 19])
def test_verzoegerung_ab_d_gleich_u_ist_entfernen(depot, D):
    _, _, vals = brute_opt(depot, 2)
    for X, v in vals.items():
        assert bf_length(depot, delay=(set(X), D)) == v


def test_verzoegerung_um_nur_1_ist_nicht_entfernen_gegenprobe(depot):
    assert bf_length(depot, delay=({0}, 1)) == 5 and bf_length(depot, {0}) == 6


def _master_per_aufzaehlung(net, k, D, start_paths):
    """Zeilenerzeugung von Hand: der Master wird durch Aufzählung aller Sperrmengen gelöst (Wert von X = min(D, kürzeste erzeugte Weglänge, die X nicht trifft)),
    Gleichstand: erste Menge in der Reihenfolge (Größe, lexikografisch); Weg nach der Sperrung: kürzester, lexikografisch kleinste Straßenliste.
    Rückgabe (Wert, Menge, Iterationen, Zeilen)."""
    paths = A.simple_paths(net)
    cuts = [(sum(net.edges[e][2] for e in P), tuple(sorted(P))) for P in start_paths]
    sets = [frozenset(X) for kk in range(k + 1) for X in itertools.combinations(range(net.E), kk)]
    it = 0
    while True:
        it += 1

        def zval(X):
            return min([D] + [length for (length, P) in cuts if not (set(P) & X)])
        zbest = max(zval(X) for X in sets)
        X = next(X for X in sets if zval(X) == zbest)
        v = bf_length(net, set(X))
        if v >= zbest:
            return v, X, it, len(cuts)
        length, P = min((length, p) for (length, p) in paths if not (set(p) & X))
        cuts.append((length, tuple(sorted(P))))


@pytest.mark.parametrize("k,D,start,erwartet", [
    (1, 6, [], (6, {0}, 2, 1)),
    (1, 6, [(0, 1), (2, 3)], (6, None, 1, 2)),
    (2, 8, [], (8, {0, 2}, 5, 4)),
    (2, 8, [(0, 1), (2, 3), (4, 5)], (8, {0, 2}, 1, 3)),
    (2, 19, [], (8, None, None, None)),
])
def test_zeilenerzeugung_von_hand_mit_master_per_aufzaehlung(depot, k, D, start, erwartet):
    v, X, it, rows = _master_per_aufzaehlung(depot, k, D, start)
    ev, eX, eit, erows = erwartet
    assert v == ev
    if eX is not None:
        assert set(X) == eX
    if eit is not None:
        assert (it, rows) == (eit, erows)


@pytest.mark.parametrize("k,opt", [(1, 6), (2, 8)])
def test_dualisierung_in_allen_drei_fassungen_liefert_den_wert_und_eine_optimale_menge(depot, k, opt):
    U, _, dG = A.prepare(depot, k)
    optsets = {frozenset(s) for s in A.enum_optimum(depot, k)["opt_sets"]}
    for mode in ("Sum", "U", "De"):
        r = A.compact_model(depot, k, mode, U, dG)
        assert r["status"] == 0 and r["proven"]
        assert r["value"] == opt and abs(r["solver_value"] - opt) < 1e-4
        assert r["X"] in optsets


@pytest.mark.parametrize("k,opt", [(1, 6), (2, 8)])
def test_lp_schranken_von_hand_big_m_entscheidet_ueber_die_schranke(depot, k, opt):
    """Drei Routen A, B, C (Längen 4, 6, 8) mit Zuschlag D = 19 teilen sich den Zuschlag-Vorrat k*D: (V-4)+(V-6)+(V-8) <= 19 k, also V <= (19 k + 18) / 3."""
    U, _, dG = A.prepare(depot, k)
    lp = {m: A.compact_model(depot, k, m, U, dG, integer=False)["lp_bound"] for m in ("Sum", "U", "De")}
    assert lp["Sum"] == pytest.approx((19 * k + 18) / 3, abs=1e-6)
    assert lp["Sum"] > opt + 1e-6                      # loses D: die LP-Schranke liegt echt über dem Optimum
    assert lp["U"] == pytest.approx(U) and lp["De"] == pytest.approx(U)
    assert lp["De"] <= lp["U"] + 1e-9 <= lp["Sum"] + 2e-9


@pytest.mark.parametrize("k,D,opt", [(2, 7, 8), (1, 5, 6)])
def test_fehlerfinder_ein_zu_kleines_d_liefert_weniger_als_das_optimum(depot, k, D, opt):
    U, _, dG = A.prepare(depot, k)
    r = A.compact_model(depot, k, "U", U, dG, Dover=D)
    assert r["status"] == 0 and r["solver_value"] < opt - 1e-6    # der Löser meldet weniger (z. B. 7 statt 8) ...
    assert r["value"] >= r["solver_value"] - 1e-6                 # ... und der Dijkstra-Wert der gelieferten Menge deckt die Lücke auf


@pytest.mark.parametrize("k,opt,start_n", [(1, 6, 2), (2, 8, 3)])
@pytest.mark.parametrize("multi", [False, True])
def test_zeilenerzeugung_mit_mip_master_liefert_den_wert(depot, k, opt, start_n, multi):
    U, paths, _ = A.prepare(depot, k)
    optsets = {frozenset(s) for s in A.enum_optimum(depot, k)["opt_sets"]}
    for start in ((), tuple(paths)):
        trace = []
        r = A.row_generation(depot, k, U, start, multi, trace=trace)
        assert r["status"] == 0 and r["value"] == opt and r["X"] in optsets
        assert trace and trace[-1]["v"] >= trace[-1]["z"] - 1e-6                      # letzte Runde: Länge nach der Sperrung = Masterwert
        assert all(t["v"] < t["z"] - 1e-6 for t in trace[:-1])                      # frühere Runden: der Master war zu optimistisch
        assert r["iters"] == len(trace)


def test_startwege_sparen_runden_am_handbeispiel(depot):
    U, paths, _ = A.prepare(depot, 2)
    ohne = A.row_generation(depot, 2, U, (), False)
    mit = A.row_generation(depot, 2, U, tuple(paths), False)
    assert mit["iters"] == 1 and ohne["iters"] > 1


def test_k_gleich_0_ist_der_kuerzeste_weg_ohne_sperrung(depot):
    assert A.enum_optimum(depot, 0)["best"] == 4
    r = A.row_generation(depot, 0, 8, (), False)
    assert r["value"] == 4 and r["X"] == frozenset()


def test_loser_status_zeitlimit_ohne_loesung_ist_kein_ergebnis(depot):
    r = A.row_generation(depot, 2, 8, (), False, time_limit=0.0)
    assert r["status"] == 1 and not r["proven"] and r["X"] is None and r["value"] is None


class _Fake:
    def __init__(self, status, x=None, fun=None):
        self.status, self.x, self.fun = status, x, fun


def test_status_1_mit_loesung_ist_nicht_bewiesen_und_status_4_wird_einmal_wiederholt(depot, monkeypatch):
    U, _, dG = A.prepare(depot, 1)
    nv = depot.N + depot.E
    x = [0.0] * nv
    x[depot.N + 1] = 1.0                                      # Straße e1 gesperrt: Wert 6
    aufrufe = []

    def zeitlimit(*args, **kw):
        aufrufe.append(kw.get("presolve", args[7] if len(args) > 7 else True))
        return _Fake(1, x, -6.0)
    monkeypatch.setattr(A, "_milp", zeitlimit)
    r = A.compact_model(depot, 1, "U", U, dG)
    assert r["status"] == 1 and not r["proven"] and r["value"] == 6 and len(aufrufe) == 1

    folge = [_Fake(4, None, None), _Fake(0, x, -6.0)]

    def numerisch(*args, **kw):
        res = folge.pop(0)
        aufrufe.append(kw.get("presolve", args[7] if len(args) > 7 else True))
        return res
    aufrufe.clear()
    monkeypatch.setattr(A, "_milp", numerisch)
    r = A.compact_model(depot, 1, "U", U, dG)
    assert r["status_first"] == 4 and r["status"] == 0 and r["proven"] and aufrufe == [True, False]   # zweiter Versuch ohne Presolve


def test_status_4_ohne_wiederholung_bleibt_status_4_und_liefert_keinen_wert(depot, monkeypatch):
    U, _, dG = A.prepare(depot, 1)
    monkeypatch.setattr(A, "_milp", lambda *a, **kw: _Fake(4))
    r = A.compact_model(depot, 1, "U", U, dG)
    assert r["status"] == 4 and r["X"] is None and r["value"] is None and not r["proven"]


def test_der_wert_kommt_aus_dijkstra_auf_der_gelieferten_menge_nicht_aus_dem_zielwert(depot, monkeypatch):
    U, _, dG = A.prepare(depot, 1)
    nv = depot.N + depot.E
    x = [0.0] * nv
    x[depot.N + 4] = 1.0                                      # Straße e4 gesperrt: der Weg A (4) bleibt frei
    monkeypatch.setattr(A, "_milp", lambda *a, **kw: _Fake(0, x, -6.0))   # der Löser behauptet 6
    r = A.compact_model(depot, 1, "U", U, dG)
    assert r["solver_value"] == 6.0 and r["value"] == 4


def test_aufzaehlung_zaehlt_kuerzeste_wege_wie_die_wegliste(depot):
    e = A.enum_optimum(depot, 1)
    cnt = A.count_shortest_paths(depot, e["dist"], e["blocked"])
    paths = A.simple_paths(depot)
    for i, row in enumerate(e["subs"]):
        blocked = {int(x) for x in row if x < depot.E}
        ok = [length for length, p in paths if not (set(p) & blocked)]
        assert cnt[i] == sum(1 for length in ok if length == min(ok))

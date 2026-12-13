"""Randfälle, an denen Kernroutinen erfahrungsgemäß brechen (DEMO-PLAYBOOK §12): kleinste Netze, k = 0, k = Zusammenhang, Gleichstände, Grenzen inklusive."""

import pytest
from helpers import bf_length, brute_opt

import idw_algorithm as A
import idw_constants as C
import idw_evaluation as ev
import idw_netz as Z


def _zwei_parallel():
    """Zwei Knoten, zwei parallele Straßen (Kosten 2 und 3): der kleinste Fall, in dem das Sperren etwas ändert."""
    return Z.Net(2, [(0, 1, 2), (0, 1, 3)], 0, 1)


def test_kleinstes_netz_mit_einer_strasse_hat_zusammenhang_1_und_kein_zulaessiges_k():
    net = Z.Net(2, [(0, 1, 5)], 0, 1)
    lam, k = ev.clamp_k(net, 3)
    assert (lam, k) == (1, 0)
    e = A.enum_optimum(net, 0)
    assert (e["best"], e["n_sets"], e["n_opt"]) == (5, 1, 1)                # k = 0: genau eine Menge (die leere)
    assert A.enum_optimum(net, 1)["best"] == Z.INF                          # k = Zusammenhang: die Sperrung trennt, der Wert ist unendlich


def test_genau_zwei_parallele_strassen_alle_verfahren():
    net = _zwei_parallel()
    assert Z.edge_conn(net) == 2 and ev.clamp_k(net, 5) == (2, 1)
    best, opt, _ = brute_opt(net, 1)
    assert best == 3 and opt == {frozenset({0})}                            # die billigere sperren
    U, paths, dG = A.prepare(net, 1)
    assert U == 3
    for mode in ("Sum", "U", "De"):
        r = A.compact_model(net, 1, mode, U, dG)
        assert (r["status"], r["value"], r["X"]) == (0, 3, frozenset({0}))
    for start, multi in (((), False), (tuple(paths), True)):
        r = A.row_generation(net, 1, U, start, multi)
        assert (r["status"], r["value"], r["X"]) == (0, 3, frozenset({0}))


def test_k_gleich_null_der_wert_ist_der_ungesperrte_und_beide_verfahren_sperren_nichts():
    net = Z.grid_net(3, 11)
    base = Z.sp_length(net)
    assert A.enum_optimum(net, 0)["best"] == base
    U, _, dG = A.prepare(net, 0)
    assert U == base                                                         # ein einziger Weg: der kürzeste
    r = A.compact_model(net, 0, "De", U, dG)
    assert (r["status"], r["value"], r["X"]) == (0, base, frozenset())
    r = A.row_generation(net, 0, U)
    assert (r["status"], r["value"], r["X"]) == (0, base, frozenset())


def test_gleichstand_zwei_gleich_lange_wege_der_wert_aendert_sich_nicht_beim_sperren_eines_davon():
    """Zwei Wege der Länge 4 (über a bzw. b): k = 1 sperrt nur einen, der andere bleibt: Wert 4, beide Sperrungen sind optimal, jede lässt einen kürzesten Weg."""
    net = Z.Net(4, [(0, 1, 2), (1, 3, 2), (0, 2, 2), (2, 3, 2)], 0, 3)
    best, opt, vals = brute_opt(net, 1)
    assert best == 4 and len(opt) == 5                                       # leere Menge und jede der vier Straßen: der andere Weg bleibt
    e = A.enum_optimum(net, 1)
    assert e["n_opt"] == 5 and set(e["opt_sets"]) == {tuple(sorted(s)) for s in opt}
    assert int(A.count_shortest_paths(net, e["dist"], e["blocked"])[0]) == 2     # ohne Sperrung zwei kürzeste Wege


def test_einheitskosten_jede_sperrmenge_ist_optimal_wenn_k_unter_dem_zusammenhang_der_umwege_liegt():
    net = Z.grid_net(3, 5, 1)
    e = A.enum_optimum(net, 2)
    assert e["best"] == Z.sp_length(net) and e["n_opt"] == e["n_sets"]


def test_zubringer_sind_nicht_sperrbar_und_nicht_gezaehlt():
    net = Z.grid_net(4, 3)
    assert net.E == 24 and len(net.sup) == 8
    assert all(e == -1 for (_, _, c, e) in net.arcs[2 * net.E:]) and all(c == 0 for (_, _, c, _) in net.arcs[2 * net.E:])
    e = A.enum_optimum(net, 2)
    assert all(x < net.E for s in e["opt_sets"] for x in s)
    assert ev.count_sets(net.E, 2) == e["n_sets"]


@pytest.mark.parametrize("family", C.FAMILIES)
@pytest.mark.parametrize("seed", [0, 1, C.SEED_MAX])
def test_seed_grenzen_inklusive_und_k_ist_nach_der_begrenzung_immer_zulaessig(family, seed):
    for k in range(C.K_MIN, C.K_MAX + 1):
        s = ev.Settings(family=family, grid=C.GRID_MIN, k=k, seed=seed)
        net = ev.build_net(s)
        lam, k_eff = ev.clamp_k(net, k)
        assert k_eff <= max(lam - 1, 0) and k_eff <= k
        if k_eff:
            assert A.prepare(net, k_eff) is not None                         # es gibt k_eff + 1 kantendisjunkte Wege


def test_regler_grenzen_gitter_3_und_6_mit_k_1():
    for g in (C.GRID_MIN, C.GRID_MAX):
        a = ev.analyse(ev.Settings(grid=g, k=1), with_trace=False)
        assert a.k_eff == 1 and a.compact["value"] == a.rows["value"] == a.best


def test_zufallsnetz_der_app_haengt_nicht_von_k_ab_aber_die_messzelle_darf_es():
    s1, s2 = ev.Settings(family="Zufallsnetz", k=1), ev.Settings(family="Zufallsnetz", k=5)
    assert ev.build_net(s1).edges == ev.build_net(s2).edges
    assert ev.build_net(s1).s == ev.build_net(s2).s


def test_depot_netz_ignoriert_gittergroesse_seed_und_cmax():
    a = ev.analyse(ev.Settings(family="Depot-Netz", grid=3, cmax=1, seed=7, k=2), with_trace=False)
    b = ev.analyse(ev.Settings(family="Depot-Netz", grid=6, cmax=9, seed=999, k=2), with_trace=False)
    assert (a.best, a.n_opt, a.opt_sets) == (b.best, b.n_opt, b.opt_sets) == (8, 2, [(0, 2), (1, 3)])


def test_eck_terminals_zusammenhang_2_und_k_wird_auf_1_begrenzt():
    a = ev.analyse(ev.Settings(terminals="ecken", k=4), with_trace=False)
    assert (a.lam, a.k_eff, a.k_req) == (2, 1, 4) and a.net.sup == []


def test_wert_unendlich_wird_nie_als_optimum_gemeldet():
    """Mit k = Zusammenhang trennt eine Menge: bf_length meldet unerreichbar; die App begrenzt davor, die Aufzählung zeigt es."""
    net = Z.depot_net()
    assert bf_length(net, {0, 2, 4}) >= Z.INF
    assert A.enum_optimum(net, 3)["best"] >= Z.INF
    assert A.enum_optimum(net, 2)["best"] < Z.INF

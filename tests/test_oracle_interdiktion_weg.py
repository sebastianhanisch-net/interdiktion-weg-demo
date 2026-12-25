"""Orakel-Tests gegen die DEFINITION der Weg-Interdiktion (DEMO-PLAYBOOK §12, ORACLE-PLAYBOOK §2).

Wahrheit: alle Sperrmengen mit höchstens k Straßen, Länge des kürzesten Weges je Menge mit einem eigenen Bellman-Ford (tests/helpers.py, kein Dijkstra mit Halde,
keine Funktion des Kerns). Dagegen laufen die vektorisierte Aufzählung, die Dualisierung in drei Fassungen von D und die Zeilenerzeugung; jeder Wert eines Lösers wird
außerdem mit Dijkstra auf der gelieferten Menge nachgerechnet. Max-Fluss: scipy gegen Edmonds-Karp gegen Schnittaufzählung gegen Schnittformel gegen Wood-MIP.
Ein absichtlich eingebauter Fehler muss jeweils gefunden werden (Mutationen als Austausch einer Funktion im Test)."""

import inspect
import itertools
import textwrap

import pytest
from helpers import bf_length, brute_opt, count_shortest_by_paths, ek_flow

import idw_algorithm as A
import idw_fluss as F
import idw_netz as Z
from idw_rng import SplitMix64


def _netze():
    """Kleine Netze aller Familien, feste Zufalls-Seeds: (Name, Netz, k, das aufgezählt wird; k = Zusammenhang gehört dazu: dort trennt eine Menge)."""
    out = []
    for cmax in (1, 3, 9):
        out.append((f"Gitter 3x3 cmax {cmax}", Z.grid_net(3, 8100 + cmax, cmax), 3))
    out.append(("Gitter 4x4 seed 8001", Z.grid_net(4, 8001), 3))
    for seed in (8002, 8003):
        out.append((f"Gitter 4x4 seed {seed}", Z.grid_net(4, seed), 2))
    out.append(("Hub-Netz seed 8101", Z.hub_net(8101), 3))
    out.append(("Hub-Netz seed 8102", Z.hub_net(8102), 2))
    for seed in (8201, 8202):
        out.append((f"Zufallsnetz seed {seed}", Z.random_net(12, 30, seed, 3), 3))
    out.append(("Gitter 4x4 Eck-Terminals", Z.grid_net(4, 8301, 9, "ecken"), 2))
    out.append(("Depot-Netz", Z.depot_net(), 3))
    return out


NETZE = _netze()
IDS = [n[0] for n in NETZE]


def vergleiche_aufzaehlung(net, k, enum_fn=None):
    """Zahl der Sperrmengen, deren vektorisierter Wert vom Bellman-Ford nach Definition abweicht."""
    enum_fn = enum_fn or A.enum_dist_full
    subs = A.all_subsets(net.E, k)
    dist, _ = enum_fn(net, subs)
    wrong = 0
    for i, row in enumerate(subs):
        blocked = {int(x) for x in row if x < net.E}
        wrong += int(int(dist[net.t][i]) != bf_length(net, blocked))
    return wrong


@pytest.mark.parametrize("name,net,k", NETZE, ids=IDS)
def test_vektorisierte_aufzaehlung_gleich_bellman_ford_fuer_jede_sperrmenge(name, net, k):
    k = min(k, Z.edge_conn(net))                       # bis k = Zusammenhang: dort trennt eine Menge, beide Wege müssen „unerreichbar“ melden
    assert vergleiche_aufzaehlung(net, k) == 0


def test_der_vergleich_findet_einen_absichtlich_eingebauten_fehler():
    """Mutation: die Aufzählung ignoriert die Sperrung (keine Straße je Menge gesperrt): das Orakel muss Abweichungen zählen."""
    def ohne_sperrung(net, subs):
        return A.enum_dist_full(net, subs[:, :0])
    assert vergleiche_aufzaehlung(Z.depot_net(), 1, ohne_sperrung) > 0


@pytest.mark.parametrize("name,net,kmax", NETZE, ids=IDS)
def test_beide_verfahren_und_alle_fassungen_gleich_der_aufzaehlung_nach_definition(name, net, kmax):
    lam = Z.edge_conn(net)
    for k in range(1, min(kmax, lam - 1) + 1):
        best, opt, _ = brute_opt(net, k)
        e = A.enum_optimum(net, k)
        assert e["best"] == best and {frozenset(s) for s in e["opt_sets"]} == opt and e["n_opt"] == len(opt)
        U, paths, dG = A.prepare(net, k)
        assert U >= best                                                     # U ist eine gültige Schranke
        for mode in ("Sum", "U", "De"):
            r = A.compact_model(net, k, mode, U, dG)
            assert r["status"] == 0 and r["value"] == best and abs(r["solver_value"] - best) < 1e-4, (name, k, mode)
            assert bf_length(net, set(r["X"])) == best and r["X"] in opt
        for start, multi in itertools.product(((), tuple(paths)), (False, True)):
            r = A.row_generation(net, k, U, start, multi)
            assert r["status"] == 0 and r["value"] == best and r["X"] in opt, (name, k, bool(start), multi)
        r = A.row_generation(net, k, net.total_cost(), (), False)            # loses D
        assert r["status"] == 0 and r["value"] == best


def test_ein_zu_kleines_d_wird_vom_orakel_gefunden():
    """Fehlerfinder: D < U liefert auf mindestens einigen Instanzen einen zu kleinen Zielwert des Lösers (das Orakel vergleicht solver_value, nicht den Dijkstra-Wert)."""
    gefunden = 0
    for seed in range(8001, 8011):
        net = Z.grid_net(4, seed)
        for k in (1, 2):
            best = brute_opt(net, k)[0]
            U, _, dG = A.prepare(net, k)
            r = A.compact_model(net, k, "U", U, dG, Dover=max(1, U // 2))
            gefunden += int(r["status"] == 0 and r["solver_value"] < best - 1e-6)
    assert gefunden >= 5


def test_zweige_jede_variante_weicht_irgendwo_ab():
    """Zweig-Test (DEMO-PLAYBOOK §0): keine Variante ist ein toter Zweig; je zwei Nachbarvarianten unterscheiden sich auf mindestens einer Instanz."""
    lp_sum_u = iters_start = rows_multi = 0
    for i in range(6):
        net = Z.grid_net(5, 9000 + i)
        U, paths, dG = A.prepare(net, 3)
        lps = [A.compact_model(net, 3, m, U, dG, integer=False)["lp_bound"] for m in ("Sum", "U", "De")]
        lp_sum_u += int(lps[0] > lps[1] + 1e-6)
        assert lps[0] >= lps[1] - 1e-9 and lps[1] >= lps[2] - 1e-9                    # die LP-Schranke wird nie weiter (D je Straße ändert sie hier nicht; Zahlen: test_claims)
        a = A.row_generation(net, 3, U, (), True)
        b = A.row_generation(net, 3, U, tuple(paths), True)
        c = A.row_generation(net, 3, U, (), False)
        iters_start += int(a["iters"] != b["iters"])
        rows_multi += int((a["rows"], a["iters"]) != (c["rows"], c["iters"]))
    assert lp_sum_u >= 1 and iters_start >= 1 and rows_multi >= 1


@pytest.mark.parametrize("seed", [8001, 8002, 8003])
def test_zaehlung_der_kuerzesten_wege_gleich_wegliste_nach_definition(seed):
    net = Z.grid_net(3, seed, 3)                       # 3x3: wenige einfache Wege, viele Gleichstände bei Kosten 1 bis 3
    paths = A.simple_paths(net)
    e = A.enum_optimum(net, 2)
    cnt = A.count_shortest_paths(net, e["dist"], e["blocked"])
    mehrfach = 0
    for i, row in enumerate(e["subs"]):
        blocked = {int(x) for x in row if x < net.E}
        soll = count_shortest_by_paths(paths, blocked)
        assert cnt[i] == soll
        mehrfach += int(soll >= 2)
    assert mehrfach >= 1                                # der Test sieht Gleichstände


def test_zaehlung_findet_einen_eingebauten_fehler():
    net = Z.grid_net(3, 8001, 3)
    paths = A.simple_paths(net)
    e = A.enum_optimum(net, 1)
    falsch = 1                                          # „immer genau ein kürzester Weg“ (Gleichstände vergessen)
    abweichungen = sum(int(falsch != count_shortest_by_paths(paths, {int(x) for x in row if x < net.E})) for row in e["subs"])
    assert abweichungen > 0


def test_der_wert_haengt_nicht_von_der_wahl_unter_gleich_kurzen_wegen_ab():
    """Optimistisch = pessimistisch (Nullsumme): der Wert einer Sperrmenge ist die Länge des kürzesten Weges, gleich welchen der gleich kurzen Wege der Folger wählt."""
    net = Z.grid_net(4, 8001, 2)
    e = A.enum_optimum(net, 2)
    paths = A.simple_paths(net)
    mehrfach = 0
    for i in e["opt_idx"][:40]:
        blocked = {int(x) for x in e["subs"][i] if x < net.E}
        ok = [length for length, p in paths if not (set(p) & blocked)]
        gleich_kurz = [length for length in ok if length == min(ok)]
        mehrfach += int(len(gleich_kurz) >= 2)
        assert set(gleich_kurz) == {e["best"]}
    assert mehrfach >= 1


# ---------------------------------------------------------------- Max-Fluss

def _fnets(capmax, base, n):
    return [F.build_flow_net(i, capmax, base) for i in range(n)]


@pytest.mark.parametrize("capmax", [1, 10])
def test_fluss_scipy_gleich_edmonds_karp_gleich_schnittaufzaehlung(capmax):
    for fn in _fnets(capmax, 8400000 + capmax, 12):
        f0 = fn.value()
        assert f0 == ek_flow(fn.n, fn.arcs, fn.caps)
        assert f0 == min(c for c, _ in F.all_cuts(fn.n, fn.arcs, fn.caps))          # Max-Flow-Min-Cut
        for e in range(len(fn.arcs)):
            assert fn.value((e,)) == ek_flow(fn.n, fn.arcs, fn.caps, {e})


@pytest.mark.parametrize("capmax", [1, 10])
def test_schnittformel_und_wood_mip_gleich_aufzaehlung(capmax):
    for fn in _fnets(capmax, 8500000 + capmax, 6):
        cuts = F.all_cuts(fn.n, fn.arcs, fn.caps)
        for k in (1, 2, 3):
            best, _ = F.enum_attack(fn, k)
            assert F.cut_formula(cuts, fn.caps, k) == best
            st, v = F.wood_mip(fn.n, fn.arcs, fn.caps, k)
            assert st == 0 and abs(v - best) < 1e-4


def test_handbeispiel_fluss_mit_parallelen_spuren_per_zwischenknoten():
    """Drei Spuren aus der Quelle mit je 5 (Schnitt C1 = 15), zwei Spuren in die Senke mit 16 und 1 (Schnitt C2 = 17): Fluss 15, Min-Schnitt C1. k = 1: die 16er-Spur
    sperren lässt den Fluss 1 (Schnitt C2, nicht minimal); innerhalb von C1 bleiben 10. k = 2: {16er, 1er} trennt (Fluss 0)."""
    arcs = sorted([(0, 1), (0, 2), (0, 3), (1, 4), (2, 4), (3, 4), (4, 5), (4, 6), (5, 7), (6, 7)])
    cap = {(0, 1): 5, (0, 2): 5, (0, 3): 5, (1, 4): 99, (2, 4): 99, (3, 4): 99, (4, 5): 99, (4, 6): 99, (5, 7): 16, (6, 7): 1}
    caps = [cap[a] for a in arcs]
    fn = F.FlowNet(8, arcs, caps)
    assert fn.value() == ek_flow(8, arcs, caps) == 15
    cuts = F.all_cuts(8, arcs, caps)
    caps_of_cuts = sorted(c for c, _ in cuts)
    assert caps_of_cuts[0] == 15 and 17 in caps_of_cuts                             # Schnitte müssen nicht minimal sein: {(0,1),(0,2),(0,3),(6,7)} hat 16
    mincut = [s for c, s in cuts if c == 15][0]
    assert {arcs[i] for i in mincut} == {(0, 1), (0, 2), (0, 3)}
    assert F.enum_attack(fn, 1)[0] == 1                                            # die 16er-Spur sperren lässt den Fluss 1
    assert min(fn.value((i,)) for i in mincut) == 10                               # im Min-Schnitt: 15 - 5 = 10
    assert F.cut_formula(cuts, caps, 1) == 1
    assert F.enum_attack(fn, 2)[0] == 0 and fn.value((arcs.index((5, 7)), arcs.index((6, 7)))) == 0     # {16er, 1er} trennt
    row = F.analyse_net(fn, (1, 2))
    assert (row["k"][1]["A"], row["k"][1]["VA"], row["k"][1]["best"]) == (0, 10, 1)


def test_einheitskapazitaet_der_beste_angriff_liegt_im_min_schnitt():
    """Mit Einheitskapazität senkt jede gesperrte Straße den Fluss um höchstens 1; ein Min-Schnitt hat F0 Straßen: der Angriff dort erreicht max(F0 - k, 0)."""
    for fn in _fnets(1, 8600000, 25):
        row = F.analyse_net(fn, (1, 2, 3))
        assert all(row["k"][k]["A"] == 1 for k in (1, 2, 3))


def test_fluss_fehlerfinder_formel_mit_den_kleinsten_statt_groessten_kapazitaeten_und_falsches_vorzeichen():
    """Mutationen: (a) Schnittformel mit den k kleinsten statt größten Kapazitäten, (b) Wood-MIP mit falschem Vorzeichen: beide weichen auf Kapazität 1 bis 10 ab."""
    nets = _fnets(10, 8700000, 15)
    abw_formel = 0
    for fn in nets:
        cuts = F.all_cuts(fn.n, fn.arcs, fn.caps)
        falsch = min(c - sum(sorted(int(fn.caps[i]) for i in s)[:2]) for c, s in cuts)
        abw_formel += int(falsch != F.enum_attack(fn, 2)[0])
    assert abw_formel >= 3
    quelle = textwrap.dedent(inspect.getsource(F.wood_mip))
    assert "r[n + m + e] = 1" in quelle
    quelle = quelle.replace("r[n + m + e] = 1", "r[n + m + e] = -1").replace("def wood_mip", "def wood_mip_falsch")
    ns = dict(vars(F))
    exec(quelle, ns)                                                  # noqa: S102  (nur im Test: absichtlich fehlerhafte Fassung)
    abw_mip = 0
    for fn in nets:
        best = F.enum_attack(fn, 2)[0]
        st, v = ns["wood_mip_falsch"](fn.n, fn.arcs, fn.caps, 2)
        abw_mip += int(st != 0 or abs(v - best) > 1e-4)
    assert abw_mip >= 3


def test_flussnetze_sind_gueltig_ohne_parallelboegen_und_mit_quelle_und_senke():
    for fn in _fnets(10, 8800000, 30):
        assert len(set(fn.arcs)) == len(fn.arcs) <= F.N_ARCS
        assert all(v != 0 and u != fn.n - 1 and u != v for u, v in fn.arcs)
        assert sum(1 for u, _ in fn.arcs if u == 0) >= 3 and sum(1 for _, v in fn.arcs if v == fn.n - 1) >= 3
        assert fn.arcs == sorted(fn.arcs)


def test_zufallsstrom_ist_splitmix64_und_nicht_pythons_random():
    r = SplitMix64(1)
    assert [r.next_u64() for _ in range(3)] == [0x910A2DEC89025CC1, 0xBEEB8DA1658EEC67, 0xF893A2EEFB32555E]


def test_zeile_eines_weges_laenger_als_d_schneidet_das_optimum_nicht_ab():
    """Mehrfachschnitte erzeugen Wege mit L > D = U. Ohne min(L, D) ist der Koeffizient D - L negativ und die Zeile zu streng: hier 18 statt 19 bei Status 0."""
    net = Z.grid_net(4, 133)
    U, _, _ = A.prepare(net, 3)
    best = brute_opt(net, 3)[0]
    assert (U, best) == (19, 19)
    r = A.row_generation(net, 3, U, (), True)
    assert r["status"] == 0 and r["value"] == best

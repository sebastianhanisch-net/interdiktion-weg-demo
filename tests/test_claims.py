"""Jede Zahl der README (Abschnitte „Befunde und Korrekturen“ und „Befunde“) und jeder Messwert der App wird hier nachgerechnet (DEMO-PLAYBOOK §4/§11a).

Zwei Richtungen: (1) jede Aussage der README steht als Zeichenkette in CLAIMS und wird aus der eingefrorenen Tabelle oder durch Neurechnen bestimmt;
(2) jede Zahl dieser Abschnitte kommt in CLAIMS vor (kein unbelegter Wert). Zeiten werden nur als Zahlen der Tabelle verglichen, nie neu gemessen."""

import re
from pathlib import Path

import pytest

import idw_algorithm as A
import idw_constants as C
import idw_evaluation as ev
import idw_messung as M
import idw_netz as Z
from idw_evaluation import de_int, de_num, de_pct

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
T = ev.load_tables()
M2 = {(c["family"], c["k"]): c for c in T["m2"]["cells"]}
LABEL = {"success": "Zeilenerzeugung schneller", "warning": "Dualisierung schneller", "info": "kein klarer Unterschied"}


def fam(c):
    return "Gitter 5×5" if c["family"] == "Gitter" else c["family"]


def stat(p):
    return f"{de_num(p['med'])} [{de_num(p['q1'])}; {de_num(p['q3'])}]"


def kinds(pairing):
    return [ev.verdict_pair("", c["pairs"][pairing])[0] for c in T["m2"]["cells"]]


def section(title):
    m = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## )", README, re.S | re.M)
    assert m, title
    return m.group(1)


def meds(pairing, cells=None):
    return [c["pairs"][pairing]["med"] for c in (cells or T["m2"]["cells"])]


# ---------------------------------------------------------------- Zahlen aus den Tabellen

def m2_claims():
    out = []
    for c in T["m2"]["cells"]:
        p = c["pairs"]["fair"]
        out.append(f"| {fam(c)} | {c['k']} | {stat(p)} | {de_pct(p['share_below_1'])} | {LABEL[ev.verdict_pair('', p)[0]]} |")
    k = kinds("fair")
    clear = [c["pairs"]["fair"]["med"] for c, kk in zip(T["m2"]["cells"], k) if kk == "success"]
    assert (k.count("success"), k.count("info"), k.count("warning")) == (6, 6, 0)
    out.append(f"In dieser Messung ist die Zeilenerzeugung in sechs von zwölf Zellen klar schneller (Median {de_num(min(clear))} bis {de_num(max(clear))}), in sechs ist kein klarer Unterschied; in keiner Zelle ist die Dualisierung klar schneller")
    h = {kk: M2[("Hub-Netz", kk)]["pairs"]["fair"] for kk in (2, 3, 4)}
    out.append(f"Hub-Netz, k = 3: Median {stat(h[3])}, die Zeilenerzeugung ist in {de_pct(h[3]['share_below_1'])} der Instanzen schneller")
    out.append(f"Auch k = 2 ({de_num(h[2]['med'])}) und k = 4 ({de_num(h[4]['med'])}) liegen so")
    g = [c["pairs"]["gegenlage"]["med"] for c in T["m2"]["cells"] if c["k"] >= 2]
    assert len(g) == 9 and all(x > 1 for x in g)
    out.append(f"Median {de_num(min(meds('strohmann')))} bis {de_num(max(meds('strohmann')))} in allen 12 Zellen")
    out.append(f"Standard gegen Standard: {de_num(min(meds('standard')))} bis {de_num(max(meds('standard')))}")
    gk = [(c["family"], c["k"]) for c, kk in zip(T["m2"]["cells"], kinds("gegenlage")) if c["k"] >= 2 and kk == "warning"]
    assert len(gk) == 5 and all(kk == "info" for c, kk in zip(T["m2"]["cells"], kinds("gegenlage")) if c["k"] >= 2 and (c["family"], c["k"]) not in gk)   # 5 von 9 klar, 4 ohne klaren Unterschied
    k1 = {c["family"]: c["pairs"]["gegenlage"]["med"] for c in T["m2"]["cells"] if c["k"] == 1}
    assert k1["Gitter"] < 1 and k1["Zufallsnetz"] < 1
    out.append(f"Median {de_num(min(g))} bis {de_num(max(g))} in allen neun Zellen mit k ≥ 2; die Dualisierung ist dort in fünf von neun Zellen klar schneller, in den übrigen vier kein klarer Unterschied "
               "(bei k = 1 nicht: im Gitter und im Zufallsnetz liegt der Median unter 1)")
    prep = [c["prep"]["med"] * 1000 for c in T["m2"]["cells"]]
    out.append(f"Median {de_num(min(prep), 1)} bis {de_num(max(prep), 1)} ms je Instanz")
    assert kinds("fair") == kinds("fair_mit_vorbereitung")
    out.append(f"(Medianverhältnisse {de_num(min(meds('fair_mit_vorbereitung')))} bis {de_num(max(meds('fair_mit_vorbereitung')))})")
    # Streuung zwischen zwei Läufen
    first = {(r["family"], r["k"]): r for r in T["m2_lauf1"]["fair"]}
    diffs = [abs(first[key]["med"] - M2[key]["pairs"]["fair"]["med"]) for key in M2]
    flips = [key for key in M2 if ev.verdict_pair("", first[key])[0] != ev.verdict_pair("", M2[key]["pairs"]["fair"])[0]]
    assert flips == [("Hub-Netz", 1), ("Zufallsnetz", 2)]
    out.append(f"Die Mediane der fairen Paarung wichen um bis zu {de_num(max(diffs))} ab; in zwei von zwölf Zellen (Hub-Netz k = 1, Zufallsnetz k = 2)")
    out.append(f"{de_int(T['m2']['pruefungen'])} Prüfungen in M2, {de_int(T['m3']['pruefungen'])} in M3")
    n5 = len(T["e5"]["arten"]) * T["e5"]["netze"]            # 200 Netze: je 1 Prüfung Max-Fluss = Min-Schnitt und je k zwei Vergleiche mit der Aufzählung
    vergl = T["e5"]["pruefungen"] - n5
    assert (n5, vergl) == (200, 1600) and vergl == n5 * 2 * len(T["e5"]["ks"])
    out.append(f"{de_int(T['e5']['pruefungen'])} in Experiment 5 (davon {de_int(vergl)} Vergleiche von Schnittformel und Wood-MIP mit der Aufzählung und {n5} Prüfungen Max-Fluss = Min-Schnitt); **0 Fehler**")
    return out


def tune_claims():
    t = {m: {r["einstellung"]: r for r in T["tune"]["verfahren"][m]["tabelle"]} for m in ("kompakt", "zeilen")}
    de_t, u_t, u11, u01 = (t["kompakt"]["'De'"]["zeit_med"], t["kompakt"]["'U'"]["zeit_med"], t["zeilen"]["('U', 1, 1)"]["zeit_med"], t["zeilen"]["('U', 0, 1)"]["zeit_med"])
    assert t["kompakt"]["'De'"]["n"] == 40 and T["tune"]["n_je_zelle"] == 8 and len(T["tune"]["cells"]) == 5
    return [f"{de_num(u11, 3)} s gegen {de_num(u01, 3)} s ohne Startwege", f"({de_num(de_t, 3)} s gegen {de_num(u_t, 3)} s mit D = U)"]


def status_claims():
    st4 = {key: c["status4"] for key, c in M2.items() if any(c["status4"].values())}
    assert st4 == {("Hub-Netz", 3): {"kt": 3, "ks": 0, "rt": 0, "rs": 0}}
    assert all(sum(c["unges"].values()) == 0 for c in T["m2"]["cells"]) and all(sum(c["unges"].values()) == 0 for c in T["m3"]["cells"])
    assert all(c["status4"] == 0 for c in T["m3"]["cells"])
    f = T["e3"]["fassungen"]
    dev = max(v["dev_max"] for v in f.values())
    assert all(v["status_first_4"] == 0 and v["status_not0"] == 0 for v in f.values())
    assert len(f) == 3 and all(v["n"] == 20 for v in f.values())
    return [f"Status 4 (numerisch) trat in {st4[('Hub-Netz', 3)]['kt']} Läufen auf", f"bis zu {de_num(dev * 1e6, 1)}·10⁻⁶ vom ganzzahligen Wert ab"]


def e3_claims():
    f = T["e3"]["fassungen"]
    names = {"Sum": "Summe aller Kosten", "U": "D = U", "De": "D je Straße"}
    out = [f"| {names[m]} | {de_num(v['time_med'], 3)} | {de_int(v['nodes_med'])} | {de_num(v['lp_ratio_med'])} | {v['correct']} von {v['n']} |" for m, v in f.items()]
    out.append(f"D = Summe {de_num(f['Sum']['time_med'], 3)} s und {de_int(f['Sum']['nodes_med'])} Knoten (Median), D = U {de_num(f['U']['time_med'], 3)} s und {de_int(f['U']['nodes_med'])} Knoten, "
               f"D je Straße {de_num(f['De']['time_med'], 3)} s und {de_int(f['De']['nodes_med'])} Knoten")
    out.append(f"Das lose D kostet hier das {de_num(f['Sum']['time_med'] / f['U']['time_med'], 1)}-Fache der Zeit von D = U")
    assert round(f["U"]["lp_ratio_med"], 2) == round(f["De"]["lp_ratio_med"], 2)
    ff = T["e3"]["fehlerfinder"]
    out.append(f"Mit D = U − 1 liefert der Löser in {ff['U-1']['solver_zu_wenig']} von {ff['U-1']['n']} Instanzen einen zu kleinen Zielwert (die gelieferte Menge war in {ff['U-1']['menge_nicht_optimal']} nicht optimal), "
               f"mit D = U ÷ 2 in {ff['U//2']['solver_zu_wenig']} von {ff['U//2']['n']} (Menge in {ff['U//2']['menge_nicht_optimal']} nicht optimal)")
    out.append(f"die Knoten fallen trotzdem von {de_int(f['U']['nodes_med'])} auf {de_int(f['De']['nodes_med'])}")
    auf = fehlerfinder_aufgedeckt()
    assert auf == {"U-1": 7, "U//2": 17}
    assert [ff[n]["solver_zu_wenig"] - auf[n] for n in ("U-1", "U//2")] == [3, 3]
    out.append("Dijkstra auf der gelieferten Sperrmenge deckt einen Teil davon auf (7 von 10 bei D = U − 1, 17 von 20 bei D = U ÷ 2: der Löserwert weicht dann vom Dijkstra-Wert ab); der Rest, 3 und 3 Fälle, zeigt sich erst im Vergleich mit der Aufzählung")
    return out


def fehlerfinder_aufgedeckt():
    """Wie oft weicht der Löserwert bei zu kleinem D vom Dijkstra-Wert der gelieferten Menge ab? Gleiche Instanzen und Rechnung wie der Fehlerfinder in tools/idw_make_tables.py (Neurechnen, 40 Läufe)."""
    insts, _ = M.make_instances("Gitter", 5, 4, 20, T["e3"]["seeds"])
    out = {}
    for name, fn in (("U-1", lambda U: U - 1), ("U//2", lambda U: U // 2)):
        n = 0
        for _, net in insts:
            U, _, dG = A.prepare(net, 4)
            r = A.compact_model(net, 4, "U", U, dG, Dover=fn(U))
            n += int(r["status"] == 0 and abs(r["solver_value"] - r["value"]) > 1e-6)
        out[name] = n
    return out


def m3_claims():
    out = []
    for c in T["m3"]["cells"]:
        p, q = c["pairs"]["zeilen_gegen_De"], c["pairs"]["De_gegen_U"]
        out.append(f"| {c['size']}×{c['size']} | {c['E']} | {c['k']} | {de_num(c['time']['U']['med'])} | {de_num(c['time']['De']['med'])} | {de_num(c['time']['rt']['med'])} | {stat(p)} | {stat(q)} |")
    cells = T["m3"]["cells"]
    zr = [c["pairs"]["zeilen_gegen_De"] for c in cells]
    assert all(p["q3"] < 1 for p in zr) and len(cells) == 9
    out.append(f"(Mediane {de_num(min(p['med'] for p in zr))} bis {de_num(max(p['med'] for p in zr))})")
    de_u = [c["pairs"]["De_gegen_U"] for c in cells]
    below = sum(1 for p in de_u if p["med"] < 1)
    enclose = sum(1 for p in de_u if p["q1"] < 1 < p["q3"])
    clear_u = [(c["size"], c["k"]) for c, p in zip(cells, de_u) if p["q1"] > 1]
    assert (below, enclose, clear_u) == (7, 8, [(7, 5)])
    out.append(f"im Median schneller, in {enclose} von 9 umschließen die Quartile 1")
    out.append(f"in {below} von 9 Zellen unter 1, aber in {enclose} von 9 Zellen umschließen die Quartile 1; in einer Zelle ({clear_u[0][0]}×{clear_u[0][0]}, k = {clear_u[0][1]})")
    out.append(f"{de_int(T['m3']['pruefungen'])} in M3")
    return out


def e4_claims():
    cells = {(c["k"], c["cmax"]): c for c in T["e4"]["cells"]}
    c1, c9 = cells[(2, 1)], cells[(2, 9)]
    nonmono = (cells[(1, 5)]["n_opt"], cells[(1, 6)]["n_opt"])
    assert nonmono[0] < nonmono[1]
    assert max(c["n_unique"] for c in T["e4"]["cells"]) == 5
    return [f"(k = 2: {de_int(c1['n_opt'])} von {de_int(c1['n_sets'])})", f"Bei cmax = 9 sind es {de_int(c9['n_opt'])} von {de_int(c9['n_sets'])} (k = 2), davon {de_pct(c9['n_multi'] / c9['n_opt'])} mit mehreren kürzesten Wegen",
            f"(k = 1: {nonmono[0]} bei cmax = 5, {nonmono[1]} bei cmax = 6)", "In keiner Zelle haben mehr als 5 von 20 Instanzen genau eine optimale Menge"]


def e5_claims():
    arten = T["e5"]["arten"]
    unit, cap = ({int(k): v for k, v in a["zusammenfassung"].items()} for a in arten.values())
    assert list(arten) == ["Einheit", "Kapazität 1 bis 10"]
    a_txt = " / ".join(de_pct(cap[k]["A"]).replace(" %", "") for k in (1, 2, 3, 4))
    n0 = " / ".join(str(cap[k]["n_A0"]) for k in (1, 2, 3, 4))
    ls = " / ".join(de_num(100 * cap[k]["L"], 1) for k in (1, 2, 3, 4))
    assert all(unit[k]["A"] == 1.0 for k in unit)
    return [f"bei Kapazität 1 bis 10 in {a_txt} % der Netze (k = 1 bis 4), bei Einheitskapazität in 100 %",
            f"({n0} von 100)", f"im Mittel um {ls} % des Ausgangsflusses höher als beim Optimum",
            f"Bei k = 4 ist das Optimum in {de_pct(cap[4]['share_zero'])} der Netze 0", f"in den {cap[4]['n_sub']} Netzen mit k kleiner als die kleinste Schnittgröße liegt der beste Angriff in {de_pct(cap[4]['A_sub'], 1)} ({round(cap[4]['A_sub'] * cap[4]['n_sub'])} von {cap[4]['n_sub']}) in einem Min-Kapazitäts-Schnitt",
            f"in allen {de_int(T['e5']['pruefungen'] - len(arten) * T['e5']['netze'])} Vergleichen mit der Aufzählung überein (dazu {len(arten) * T['e5']['netze']} Prüfungen Max-Fluss = Min-Schnitt)",
            f"Kapazität 1 bis 10: {a_txt} % (k = 1 bis 4, 100 Netze)", f"bei k = 4 ist das Optimum in {de_pct(cap[4]['share_zero'])} der Netze 0.",
            "Einheitskapazität: 100 %"]


def preset_claims():
    out = []
    a = ev.analyse(ev.Settings(**C.PRESETS["Standardfall: Gitter 5×5, k = 2"]), with_trace=False)
    out.append(f"{de_int(a.n_sets)} Sperrmengen, Optimum {a.best} Minuten (ohne Sperrung {a.base}), {a.n_opt} von {a.n_sets} Mengen optimal, davon {a.n_multi} mit mehreren kürzesten Wegen")
    a = ev.analyse(ev.Settings(**C.PRESETS["Depot-Netz (Handbeispiel von Hand)"]), with_trace=False)
    out.append(f"{a.best} gegen {a.base} Minuten, {a.n_opt} von {a.n_sets} Mengen optimal")
    a = ev.analyse(ev.Settings(**C.PRESETS["Einheitskosten: jede Sperrung ist optimal"]), with_trace=False)
    assert a.n_opt == a.n_sets == 102_091 and a.best == a.base == 4
    out.append(f"alle {de_int(a.n_sets)} Mengen optimal, der Weg bleibt bei {a.best} Minuten")
    a = ev.analyse(ev.Settings(**C.PRESETS["Hub-Netz, k = 3"]), with_trace=False)
    out.append(f"{a.best} gegen {a.base} Minuten, {a.n_opt} von {de_int(a.n_sets)}")
    a = ev.analyse(ev.Settings(**C.PRESETS["Zufallsnetz, k = 2"]), with_trace=False)
    out.append(f"{a.best} gegen {a.base} Minuten, {a.n_opt} von {a.n_sets}")
    a = ev.analyse(ev.Settings(**C.PRESETS["Eck-Terminals: k wird begrenzt"]), with_trace=False)
    out.append(f"Zusammenhang {a.lam}, k wird auf {a.k_eff} begrenzt, {a.best} gegen {a.base} Minuten, {a.n_opt} von {a.n_sets} (U = {a.U})")
    a = ev.analyse(ev.Settings(**C.PRESETS["Hohes k: Gitter 6×6, k = 5"]), with_trace=False)
    assert a.compact["value"] == a.rows["value"]
    out.append(f"{de_int(a.n_sets)} Mengen, keine Aufzählung, beide Verfahren liefern {a.compact['value']} (ohne Sperrung {a.base})")
    return out


def netz_claims():
    hub = [c for c in T["m2"]["cells"] if c["family"] == "Hub-Netz"]
    zuf = [c for c in T["m2"]["cells"] if c["family"] == "Zufallsnetz"]
    assert {c["lam_min"] for c in hub} == {c["lam_max"] for c in hub} == {8} and all(c["E"] == 22 for c in hub)
    assert min(c["lam_min"] for c in zuf) == 2 and max(c["lam_max"] for c in zuf) == 7
    assert [c["lam_med"] for c in zuf] == [4.0, 4.5, 5.0, 5.0]
    g = Z.grid_net(5, 1)
    assert (g.E, Z.edge_conn(g)) == (40, 5) and Z.grid_net(8, 1).E == 112 and Z.edge_conn(Z.grid_net(4, 1, 9, "ecken")) == 2
    assert Z.depot_net().E == 7 and Z.edge_conn(Z.depot_net()) == 3
    return ["| 2g(g−1) (5×5: 40; 8×8: 112) |", "| 22 | 1 bis 9 | in den Messzellen 8 (bei anderen Zufalls-Seeds auch 7 oder 5) |",
            "| 30 | 1 bis 9 | in den Messzellen 2 bis 7 (Median 4 bis 5 je Zelle), bei anderen Zufalls-Seeds auch höher |", "| 7 | 1 bis 4 | 3 |"]


CLAIM_FUNCS = [m2_claims, tune_claims, status_claims, e3_claims, m3_claims, e4_claims, e5_claims, preset_claims, netz_claims]
CLAIMS = [c for f in CLAIM_FUNCS for c in f()]


@pytest.mark.parametrize("claim", CLAIMS)
def test_readme_enthaelt_die_nachgerechnete_aussage(claim):
    assert claim in README, claim


def test_jede_zahl_der_befundabschnitte_ist_in_einer_nachgerechneten_aussage():
    """Jedes Zahlen-Token (ohne einstellige) der Abschnitte „Befunde“ und der Spalten 2 und 3 von „Befunde und Korrekturen“ muss in CLAIMS vorkommen."""
    korr = section("Befunde und Korrekturen gegenüber dem Plan")
    rows = [r for r in korr.splitlines() if r.startswith("|") and not r.startswith("|---") and "Plan sagte" not in r]
    text = " ".join(" ".join(r.split("|")[2:4]) for r in rows) + section("Befunde (gemessen, keine Behauptungen)")
    claims_text = " ".join(CLAIMS) + " " + " ".join(C.PRESET_HELP.values())
    pruefer_zahlen = {"600"}            # 600 weitere Hub-Netz-Läufe mit zweimal Status 4 auch nach der Wiederholung: Zahl der unabhängigen Prüfung (2026-12-13), nicht in den Tabellen
    plan_zitate = {"22,000001", "57"} | pruefer_zahlen   # Zahlen des Plans, die in der Spalte „Hier gemessen“ bzw. „Was geändert wurde“ als Zitat stehen (GEGENLESEN_PLAENE_B.md, PLAN-03)
    grenzen = f"{de_int(C.ENUM_LIMIT)} {Z.grid_net(12, 1).E}"   # 110 000 (ENUM_LIMIT, getestet in test_edge_cases/test_presets) und 264 Straßen des 12×12-Gitters (außerhalb des Messbereichs)
    fehlend = sorted({t for t in re.findall(r"\d+(?:,\d+)?", text) if len(t) > 1 and t not in claims_text + " " + grenzen and t not in plan_zitate})
    assert not fehlend, f"Zahlen ohne Nachrechnung in tests/test_claims.py: {fehlend}"


def test_verweise_der_readme_stehen_im_repo():
    assert "`tests/test_claims.py`" in README and "tests/test_oracle_interdiktion_weg.py" in README
    for name in re.findall(r"`(tests/test_[a-z_]+\.py)`", README):
        assert (ROOT / name).exists(), name
    for name in re.findall(r"`(idw_[a-z_]+\.py|tools/[a-z_]+\.py|modul_frisch\.py)`", README):
        assert (ROOT / name).exists(), name


def test_dateistruktur_listet_jede_datei_im_wurzelordner():
    listed = set(re.findall(r"^\| `([^`]+)` \|", section("Dateistruktur"), re.M))
    actual = {p.name for p in ROOT.glob("*.py")} | {"idw_tabellen.json", "requirements.txt", "requirements-dev.txt"}
    assert actual <= listed, sorted(actual - listed)


# ---------------------------------------------------------------- Zahlen der App

def test_praesets_hilfetexte_zahlen_stimmen():
    assert ev.count_sets(40, 2) == 821 and ev.count_sets(40, 4) == 102_091 and ev.count_sets(60, 5) == 5_985_198
    a = ev.analyse(ev.Settings(**C.PRESETS["Depot-Netz (Handbeispiel von Hand)"]), with_trace=False)
    assert (a.n_opt, a.best) == (2, 8) and "Optimum 8, genau zwei optimale Sperrmengen" in C.PRESET_HELP["Depot-Netz (Handbeispiel von Hand)"]


def test_app_zeigt_die_verdikte_der_tabellen(tmp_path):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=300)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    texte = [str(e.value) for kind in (at.info, at.success, at.warning) for e in kind]
    assert ev.verdict_big_m(T["e3"]["fassungen"])[1] in texte
    assert ev.verdict_hohes_k(T["m3"]["cells"])[1] in texte
    assert ev.verdict_kostenskala([c for c in T["e4"]["cells"] if c["k"] == 2])[1] in texte           # Standard-k = 2
    sums = tuple({int(k): v for k, v in a["zusammenfassung"].items()} for a in T["e5"]["arten"].values())
    assert ev.verdict_fluss(sums, "Einheit", "Kapazität 1 bis 10")[1] in texte
    cell = ev.find_cell(T, "Gitter", 5, 2)
    assert ev.verdict_pair("Aktuelle Zelle (Gitter 5×5, k = 2)", cell["pairs"]["fair"])[1] in texte


def test_zweige_de_gegen_u_unterscheiden_sich_in_der_tabelle():
    f = T["e3"]["fassungen"]
    assert f["De"]["nodes_med"] != f["U"]["nodes_med"] != f["Sum"]["nodes_med"]

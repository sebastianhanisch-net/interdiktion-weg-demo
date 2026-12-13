"""Eingefrorene Messtabellen (idw_tabellen.json): Aufbau, Zählungen, Abgleich mit den Konstanten der App und Stichproben-Nachrechnung.

Zeiten sind Verteilungen auf einem belasteten Rechner und werden hier nie geprüft (weder Werte noch Reihenfolgen als Gleichheit); deterministisch sind die Zählungen
(Sperrmengen, optimale Mengen, Optima, Flüsse). Die volle Nachrechnung ist `python tools/idw_make_tables.py --check` (mehrere Minuten); die Tests rechnen Stichproben nach,
mit IDW_FULL_CHECK=1 auch die volle Nachprüfung."""

import importlib.util
import os
from math import comb
from pathlib import Path

import pytest

import idw_constants as C
import idw_evaluation as ev
import idw_messung as M

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("idw_make_tables", ROOT / "tools" / "idw_make_tables.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)


@pytest.fixture(scope="module")
def tables():
    return ev.load_tables()


def test_alle_teile_sind_da_und_ohne_fehler(tables):
    assert {"tune", "m2", "m3", "e3", "e4", "e5", "meta"} <= set(tables)
    for key in ("m2", "m3", "e3", "e5"):
        assert tables[key]["pruefungen"] > 0 and tables[key]["fehler"] == 0, key
    assert tables["meta"]["stand"] and tables["meta"]["scipy"]


def test_konstanten_der_app_sind_die_gewinner_der_abstimmung(tables):
    comp, rows = T.tuned_from_table(tables)
    assert comp == C.TUNED_COMPACT and tuple(rows) == C.TUNED_ROWS
    assert tuple(tables["m2"]["abgestimmt"]["zeilen"]) == C.TUNED_ROWS and tables["m2"]["abgestimmt"]["kompakt"] == C.TUNED_COMPACT
    for method in ("kompakt", "zeilen"):
        v = tables["tune"]["verfahren"][method]
        assert v["gewinner"] == v["gewinner_nach_rang"], "Zeit und Rangplatz müssen denselben Gewinner nennen, sonst ist die Abstimmung nicht eindeutig"


def test_seeds_der_messungen_sind_getrennt():
    s = T.SEEDS
    ranges = {"tune": range(s["tune"], s["tune"] + 8 * 5 * 30), "m2": range(s["m2"], s["m2"] + 20 * 30), "m3": range(s["m3"], s["m3"] + 8 * 30),
              "e3": range(s["e3"], s["e3"] + 20 * 30), "e4": range(s["e4"], s["e4"] + 20),
              "e5_einheit": range(s["e5_einheit"], s["e5_einheit"] + 100), "e5_kap": range(s["e5_kap"], s["e5_kap"] + 100)}
    names = list(ranges)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert not (set(ranges[a]) & set(ranges[b])), (a, b)


def test_m2_zellen_aufbau(tables):
    cells = tables["m2"]["cells"]
    assert [(c["family"], c["k"]) for c in cells] == [(f, k) for f in ("Gitter", "Hub-Netz", "Zufallsnetz") for k in (1, 2, 3, 4)]
    for c in cells:
        assert c["n"] == 20 and c["drawn"] >= 20 and c["lam_min"] >= c["k"] + 1
        assert {"fair", "standard", "strohmann", "gegenlage", "fair_mit_vorbereitung"} == set(c["pairs"])
        assert c["pairs"]["fair"]["n"] + sum(c["unges"].values()) >= 0
    assert [c["E"] for c in cells if c["family"] == "Gitter"] == [40] * 4 and [c["E"] for c in cells if c["family"] == "Hub-Netz"] == [22] * 4
    assert [c["E"] for c in cells if c["family"] == "Zufallsnetz"] == [30] * 4


def test_m3_zellen_aufbau(tables):
    cells = tables["m3"]["cells"]
    assert [(c["size"], c["k"]) for c in cells] == [(g, k) for g, ks in T.M3_CELLS for k in ks]
    for c in cells:
        assert c["E"] == 2 * c["size"] * (c["size"] - 1) and c["n"] == 8 and c["lam"] == c["size"] and c["k"] < c["lam"]


def test_e4_zaehlungen(tables):
    seeds = 20
    for c in tables["e4"]["cells"]:
        assert c["n_sets"] == seeds * sum(comb(40, i) for i in range(c["k"] + 1))
        assert c["n_opt"] <= c["n_sets"] and c["n_multi"] <= c["n_opt"] and c["sum_best"] >= c["sum_base"]
        if c["cmax"] == 1:
            assert c["n_opt"] == c["n_sets"] and c["n_all_opt"] == seeds and c["sum_best"] == c["sum_base"] == 80   # Einheitskosten: Weg 4, 20 Instanzen
    assert {(c["k"], c["cmax"]) for c in tables["e4"]["cells"]} == {(k, m) for k in (1, 2, 3, 4) for m in range(1, 10)}


def test_e5_zeilen_und_zusammenfassung_stimmen_ueberein(tables):
    e5 = tables["e5"]
    for name, art in e5["arten"].items():
        assert len(art["zeilen"]) == e5["netze"] == 100
        for k in map(str, e5["ks"]):
            s = art["zusammenfassung"][k]
            assert s["A"] == sum(z["k"][k]["A"] for z in art["zeilen"]) / 100 and s["n_A0"] == sum(1 - z["k"][k]["A"] for z in art["zeilen"])
            assert s["share_zero"] == sum(z["k"][k]["best"] == 0 for z in art["zeilen"]) / 100
            assert s["dev_formula"] == 0 and s["dev_mip"] == 0


def test_stichprobe_e4_nachgerechnet(tables):
    seeds = list(range(T.SEEDS["e4"], T.SEEDS["e4"] + 20))
    stored = {(c["k"], c["cmax"]): c for c in tables["e4"]["cells"]}
    for k in (1, 2):
        for cmax in (1, 5, 9):
            assert ev.kostenskala_zelle(k, cmax, seeds) == stored[(k, cmax)], (k, cmax)


def test_stichprobe_e5_nachgerechnet(tables):
    e5 = tables["e5"]
    ks = tuple(e5["ks"])
    for name, art in e5["arten"].items():
        rows = ev.flow_rows(art["capmax"], art["base"], 8, ks)
        for r, stored in zip(rows, art["zeilen"]):
            assert (r["F0"], r["kc"], r["n_mincuts"]) == (stored["F0"], stored["kc"], stored["n_mincuts"])
            for k in ks:
                assert {x: r["k"][k][x] for x in ("best", "VA", "A")} == stored["k"][str(k)]


def test_stichprobe_m2_wahrheit_nachgerechnet(tables):
    for cell in tables["m2"]["cells"]:
        if (cell["family"], cell["k"]) not in {("Gitter", 1), ("Hub-Netz", 2), ("Zufallsnetz", 3)}:
            continue
        insts, drawn = M.make_instances(cell["family"], cell["size"], cell["k"], 20, T.SEEDS["m2"])
        assert drawn == cell["drawn"]
        best = n_opt = 0
        for _, net in insts:
            e = T.A.enum_optimum(net, cell["k"])
            best, n_opt = best + int(e["best"]), n_opt + int(e["n_opt"])
        assert cell["truth"] == dict(opt_sum=best, n_opt_sum=n_opt)


@pytest.mark.skipif(not os.environ.get("IDW_FULL_CHECK"), reason="volle Nachprüfung dauert Minuten: IDW_FULL_CHECK=1 oder python tools/idw_make_tables.py --check")
def test_volle_nachpruefung_der_deterministischen_teile():
    assert T.check(["e4", "e5", "m2"]) == 0

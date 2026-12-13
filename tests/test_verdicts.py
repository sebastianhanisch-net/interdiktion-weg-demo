"""Verdikte als reine Funktionen: jede Aussage, jeder Zweig, mit synthetischen Eingaben (DEMO-PLAYBOOK §12); die Zahlen im Text kommen aus den Eingaben."""

import idw_constants as C
import idw_evaluation as ev
import idw_netz as Z


def _analysis(**kw):
    net = Z.depot_net()
    base = dict(settings=ev.Settings(family="Depot-Netz"), net=net, lam=3, k_req=2, k_eff=2, base=4, n_sets=29, enumerated=True, best=8, n_opt=2, n_multi=1,
                compact=dict(status=0, value=8, solver_value=8.0), rows=dict(status=0, value=8, solver_value=8.0))
    base.update(kw)
    return ev.Analysis(**base)


def test_verdict_wahrheit_alle_zweige():
    assert ev.verdict_wahrheit(_analysis())[0] == "success"
    kind, text = ev.verdict_wahrheit(_analysis())
    assert "8 Minuten" in text and "2 von 29" in text and "ohne Sperrung 4" in text
    assert ev.verdict_wahrheit(_analysis(k_eff=0))[0] == "info"
    kind, text = ev.verdict_wahrheit(_analysis(compact=dict(status=1, value=None, solver_value=None)))
    assert kind == "warning" and "nicht bewiesen" in text
    kind, text = ev.verdict_wahrheit(_analysis(rows=dict(status=0, value=7, solver_value=7.0)))
    assert kind == "error" and "Aufzählung 8, Dualisierung 8, Zeilenerzeugung 7" in text
    kind, text = ev.verdict_wahrheit(_analysis(best=4, n_opt=29))
    assert kind == "error"                                                    # Aufzählung 4, Verfahren 8: die Abweichung wird gemeldet
    kind, text = ev.verdict_wahrheit(_analysis(best=8, base=8, n_opt=29))
    assert kind == "info" and "keine Wirkung" in text and "29 von 29" in text
    kind, text = ev.verdict_wahrheit(_analysis(enumerated=False, best=None, n_sets=5_985_198))
    assert kind == "success" and "5 985 198" in text and "Aufzählung nicht möglich" in text
    kind, text = ev.verdict_wahrheit(_analysis(enumerated=False, best=None, rows=dict(status=0, value=7, solver_value=7.0)))
    assert kind == "error"


def _stat(med, q1, q3, below, n=20):
    return dict(n=n, med=med, q1=q1, q3=q3, share_below_1=below)


def test_verdict_pair_alle_zweige_und_gleichstand_im_rauschen():
    assert ev.verdict_pair("A", _stat(0.3, 0.2, 0.6, 0.9))[0] == "success"
    assert ev.verdict_pair("A", _stat(2.0, 1.2, 3.0, 0.1))[0] == "warning"
    kind, text = ev.verdict_pair("A", _stat(1.13, 0.71, 2.88, 0.4))
    assert kind == "info" and "kein klarer Unterschied (die Instanzen streuen um 1)" in text and "Rauschen" not in text and "1,13 [0,71; 2,88]" in text and "40 %" in text
    assert ev.verdict_pair("A", _stat(1.0, 0.5, 1.0, 0.5))[0] == "info"       # q3 = 1 genau: nicht „klar schneller“
    assert ev.verdict_pair("A", _stat(1.0, 1.0, 2.0, 0.5))[0] == "info"       # q1 = 1 genau: nicht „klar langsamer“
    kind, text = ev.verdict_pair("A", _stat(0.3, 0.2, 0.6, 0.9, n=5))
    assert kind == "warning" and "zu wenige" in text
    assert ev.verdict_pair("A", _stat(None, None, None, None, n=0))[0] == "warning"
    assert ev.verdict_pair("A", _stat(0.3, 0.2, 0.6, 0.9, n=5), min_n=5)[0] == "success"


def test_verdikt_der_eingefrorenen_m2_zellen_haengt_nur_von_den_quartilen_ab():
    t = ev.load_tables()
    for cell in t["m2"]["cells"]:
        for name, st in cell["pairs"].items():
            if st["n"] < 12:
                continue
            kind = ev.verdict_pair("x", st)[0]
            assert kind == ("success" if st["q3"] < 1 else "warning" if st["q1"] > 1 else "info"), (cell["family"], cell["k"], name)


def test_verdict_big_m_nennt_die_zahlen_der_eingabe():
    rows = {m: dict(n=20, nodes_med=n, time_med=t) for m, n, t in (("Sum", 125.5, 0.223), ("U", 1.0, 0.026), ("De", 0.0, 0.01))}
    kind, text = ev.verdict_big_m(rows)
    assert kind == "info" and "125,5 (D = Summe)" in text and "1,0 (D = U)" in text and "0,223 s" in text and "20 Instanzen" in text


def _zelle(k, cmax, n_opt, n_multi, n_sets=1000, n_all=0):
    return dict(k=k, cmax=cmax, n_inst=20, n_sets=n_sets, n_opt=n_opt, n_multi=n_multi, n_unique=3, n_all_opt=n_all)


def test_verdict_kostenskala():
    kind, text = ev.verdict_kostenskala([_zelle(2, 1, 1000, 1000, n_all=20), _zelle(2, 9, 40, 10)])
    assert kind == "info" and "cmax = 1: 1 000 von 1 000" in text and "alle: 20 von 20" in text and "25 %" in text and "cmax = 9: 40 von 1 000" in text
    kind, text = ev.verdict_kostenskala([_zelle(2, 1, 0, 0), _zelle(2, 9, 0, 0)])
    assert "0 %" in text                                                       # kein Nenner null


def _zelle_hoch(med, q1, q3, de_u=0.9, unges=0):
    return dict(unges=dict(U=unges, De=0, rt=0), pairs=dict(zeilen_gegen_De=dict(med=med, q1=q1, q3=q3), De_gegen_U=dict(med=de_u)))


def test_verdict_hohes_k_alle_zweige():
    kind, text = ev.verdict_hohes_k([_zelle_hoch(0.2, 0.1, 0.4), _zelle_hoch(0.3, 0.2, 0.9)])
    assert kind == "success" and "In 2 von 2 Zellen" in text and "0,20 bis 0,30" in text
    kind, text = ev.verdict_hohes_k([_zelle_hoch(2.0, 1.5, 3.0), _zelle_hoch(3.0, 2.2, 4.0)])
    assert kind == "warning" and "durchgehend schneller" in text
    kind, text = ev.verdict_hohes_k([_zelle_hoch(0.2, 0.1, 0.4), _zelle_hoch(1.1, 0.8, 1.5)])
    assert kind == "info" and "in 1 umschließen die Quartile 1" in text
    kind, text = ev.verdict_hohes_k([_zelle_hoch(None, None, None)])
    assert kind == "warning"
    kind, text = ev.verdict_hohes_k([_zelle_hoch(0.2, 0.1, 0.4, unges=3)])
    assert "Ungelöste Läufe innerhalb des Zeitlimits: 3" in text


def _summary(a_vals, l_vals, n=100):
    return {k: dict(A=a, L=l, n=n, n_A0=round(n * (1 - a))) for k, (a, l) in enumerate(zip(a_vals, l_vals), start=1)}


def test_verdict_fluss_nennt_a_je_k_und_l_nur_wo_es_netze_mit_a_null_gibt():
    kind, text = ev.verdict_fluss((_summary([1.0, 1.0], [None, None]), _summary([0.9, 0.8], [0.25, 0.5])), "Einheit", "Kapazität")
    assert kind == "info"
    assert "Einheit: Angriff in einem Min-Kapazitäts-Schnitt in k = 1: 100 %, k = 2: 100 %. Kapazität:" in text      # keine Lücke ohne Netze mit A = 0
    assert "k = 1: 90 %, k = 2: 80 %." in text
    assert "k = 1: 10 von 100 Netzen, Fluss im Mittel um 25,0 % des Ausgangsflusses höher als beim Optimum" in text
    assert "k = 2: 20 von 100 Netzen, Fluss im Mittel um 50,0 %" in text


def test_preset_hilfetexte_nennen_nur_die_gezaehlten_mengen():
    assert ev.count_sets(40, 2) == 821 and ev.count_sets(40, 4) == 102_091 and ev.count_sets(60, 5) == 5_985_198
    assert "821" in C.PRESET_HELP["Standardfall: Gitter 5×5, k = 2"] and "102 091" in C.PRESET_HELP["Einheitskosten: jede Sperrung ist optimal"]
    assert "5 985 198" in C.PRESET_HELP["Hohes k: Gitter 6×6, k = 5"]

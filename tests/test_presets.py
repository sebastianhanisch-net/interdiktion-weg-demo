"""Presets: Vollständigkeit, gültige Werte, Standard-Preset = Standardeinstellungen; jedes Preset zeigt, was sein Name sagt."""

import pytest

import idw_algorithm as A
import idw_constants as C
import idw_evaluation as ev
import idw_netz as Z
import idw_presets as P

STANDARD = "Standardfall: Gitter 5×5, k = 2"


def test_every_preset_has_help_and_all_keys():
    assert set(C.PRESETS) == set(C.PRESET_HELP)
    for name, preset in C.PRESETS.items():
        assert set(preset) == set(P.PRESET_KEYS), name
        assert C.PRESET_HELP[name]


def test_preset_values_are_inside_the_control_bounds():
    for name, p in C.PRESETS.items():
        assert p["family"] in C.FAMILIES and p["terminals"] in C.TERMINALS, name
        assert C.GRID_MIN <= p["grid"] <= C.GRID_MAX and C.K_MIN <= p["k"] <= C.K_MAX, name
        assert C.CMAX_MIN <= p["cmax"] <= C.CMAX_MAX and 0 <= p["seed"] <= C.SEED_MAX, name


def test_default_preset_equals_the_default_settings():
    assert next(iter(C.PRESETS)) == STANDARD
    assert ev.Settings(**C.PRESETS[STANDARD]) == ev.Settings()


def test_setting_specs_cover_every_preset_key():
    assert set(P.PRESET_KEYS.values()) == set(P.SETTING_SPECS)


def test_specs_defaults_are_the_default_settings():
    s = ev.Settings()
    assert [P.SETTING_SPECS[k].default for k in ("family_sel", "grid_slider", "terminals_sel", "cmax_slider", "k_slider", "seed_input")] == \
           [s.family, s.grid, s.terminals, s.cmax, s.k, s.seed]


def _a(name):
    return ev.analyse(ev.Settings(**C.PRESETS[name]), with_trace=False)


def test_standardfall_zaehlt_821_sperrmengen_und_zeigt_eine_wirkung():
    a = _a(STANDARD)
    assert (a.net.E, a.lam, a.k_eff, a.n_sets) == (40, 5, 2, 821) and a.enumerated
    assert a.best > a.base                            # das Sperren hat eine Wirkung


def test_depot_preset_ist_das_handbeispiel():
    a = _a("Depot-Netz (Handbeispiel von Hand)")
    assert (a.net.E, a.lam, a.k_eff, a.best, a.base, a.n_opt, a.U) == (7, 3, 2, 8, 4, 2, 8)


def test_einheitskosten_preset_alle_102091_mengen_sind_optimal_ohne_wirkung():
    a = _a("Einheitskosten: jede Sperrung ist optimal")
    assert a.n_sets == a.n_opt == 102091 and a.best == a.base == 4
    kind, text = ev.verdict_wahrheit(a)
    assert kind == "info" and "keine Wirkung" in text and "102 091" in text      # ein Preset ohne Effekt meldet keinen Effekt


def test_hub_und_zufall_presets_sind_die_beschriebenen_netze():
    a = _a("Hub-Netz, k = 3")
    assert (a.net.E, a.k_eff) == (22, 3)
    b = _a("Zufallsnetz, k = 2")
    assert (b.net.N, b.net.E, b.k_eff) == (12, 30, 2)


def test_eck_terminals_preset_wird_auf_k_gleich_1_begrenzt():
    a = _a("Eck-Terminals: k wird begrenzt")
    assert a.lam == 2 and a.k_req == 3 and a.k_eff == 1 and a.net.sup == []


def test_hohes_k_preset_hat_keine_aufzaehlung_und_beide_verfahren_stimmen_ueberein():
    a = _a("Hohes k: Gitter 6×6, k = 5")
    assert (a.net.E, a.k_eff, a.n_sets) == (60, 5, 5_985_198) and not a.enumerated and a.best is None
    assert a.compact["status"] == 0 and a.rows["status"] == 0
    assert a.compact["value"] == a.rows["value"] and a.dist_ok
    kind, text = ev.verdict_wahrheit(a)
    assert kind == "success" and "Aufzählung nicht möglich" in text


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_jedes_preset_liefert_bewiesene_werte_aus_beiden_verfahren(name):
    a = _a(name)
    assert a.compact["status"] == 0 and a.rows["status"] == 0
    assert a.compact["value"] == a.rows["value"] >= a.base
    assert a.compact["value"] <= a.U
    if a.enumerated:
        assert a.compact["value"] == a.best
        assert tuple(sorted(a.compact["X"])) in set(A.enum_optimum(a.net, a.k_eff)["opt_sets"])


def test_zufallsnetz_haengt_nicht_von_k_ab():
    n1 = ev.build_net(ev.Settings(family="Zufallsnetz", k=1))
    n5 = ev.build_net(ev.Settings(family="Zufallsnetz", k=5))
    assert (n1.edges, n1.s, n1.t) == (n5.edges, n5.s, n5.t)
    assert Z.edge_conn(n1) == Z.edge_conn(n5)

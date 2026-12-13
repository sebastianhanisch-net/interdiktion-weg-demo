"""End-to-end Smoke-Test via Streamlits offiziellem AppTest-Framework: laedt app.py mit den
Standardeinstellungen, klickt jeden Preset-Button und faehrt jeden Slider an seine Grenzen und prueft, dass
kein Python-Fehler auftritt - insbesondere `streamlit.errors.StreamlitDuplicateElementId` (mehrere
st.plotly_chart-Aufrufe ohne eindeutiges key= koennen zufaellig identischen Inhalt rendern und kollidieren)
und `StreamlitAPIException` bei Slidern mit berechneten Grenzen (min == max)."""

import os

from streamlit.testing.v1 import AppTest

APP_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
TIMEOUT = int(os.environ.get("APPTEST_TIMEOUT", "300"))  # unter Last (parallele Läufe) reichen 180 s nicht immer; Umgebungsvariable zum Anpassen
AUTOPLAY_MARKER = "\u25b6"  # Auto-Play-Buttons (Animation mit sleep) im Smoke-Test auslassen


def _fresh_app() -> AppTest:
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=TIMEOUT)
    assert not at.exception, [str(e) for e in at.exception]
    return at


def test_app_loads_without_exception():
    _fresh_app()


def test_every_button_click_does_not_raise():
    labels = [b.label for b in _fresh_app().button]
    assert labels, "keine Buttons gefunden"
    for index, label in enumerate(labels):
        if AUTOPLAY_MARKER in label:
            continue
        at = _fresh_app()
        at.button[index].click().run(timeout=TIMEOUT)
        assert not at.exception, (label, [str(e) for e in at.exception])


def test_every_slider_at_its_min_and_max_does_not_raise():
    labels = [s.label for s in _fresh_app().slider]
    assert labels, "keine Slider gefunden"
    for index, label in enumerate(labels):
        for edge in ("min", "max"):
            at = _fresh_app()
            slider = at.slider[index]
            value = slider.min if edge == "min" else slider.max
            if isinstance(slider.value, int):
                value = int(value)
            slider.set_value(value).run(timeout=TIMEOUT)
            assert not at.exception, (label, edge, [str(e) for e in at.exception])


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Zusatztests dieser Demo (unterhalb der Vorlage): Presets, Randfälle der Regler, Reihenfolge der Abschnitte, Permalink, Probelauf.

import pytest  # noqa: E402

import idw_constants as C  # noqa: E402

TEXT_ELEMENTS = ("markdown", "caption", "info", "success", "warning", "error", "subheader", "title")


def _walk(block, parts):
    """Texte in Dokumentreihenfolge (Blöcke wie Expander rekursiv)."""
    for child in block.children.values():
        if hasattr(child, "children") and child.children:
            if getattr(child, "label", None) and type(child).__name__ == "Expander":
                parts.append(str(child.label))
            _walk(child, parts)
        elif type(child).__name__.lower() in TEXT_ELEMENTS:
            parts.append(str(child.value))


def _all_text(at) -> str:
    parts = []
    _walk(at.main, parts)
    return "\n".join(parts)


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_jedes_preset_laeuft_und_zeigt_kernfrage_ohne_fehlerverdikt(name):
    at = _fresh_app()
    at.sidebar.button(key=f"preset_{name}").click().run(timeout=TIMEOUT)
    assert not at.exception, [str(e) for e in at.exception]
    assert not at.error, [str(e.value) for e in at.error]                      # kein „Abweichung“-Verdikt, kein Fehlertext
    assert any("Kernfrage" in m.value for m in at.markdown)
    assert at.sidebar.selectbox(key="family_sel").value == C.PRESETS[name]["family"]


def test_eck_terminals_preset_meldet_die_begrenzung_von_k():
    at = _fresh_app()
    at.sidebar.button(key="preset_Eck-Terminals: k wird begrenzt").click().run(timeout=TIMEOUT)
    assert any("nur 2 kantendisjunkte Wege" in i.value and "k = 1" in i.value for i in at.info)


def test_reihenfolge_der_abschnitte_und_pflichtaussagen():
    text = _all_text(_fresh_app())
    marken = ["So funktioniert Weg-Interdiktion", "## 🎯 Ergebnis", "## ❓ Kernfrage", "🔬 Experiment 2", "🔬 Experiment 3", "🔬 Experiment 4", "🔬 Experiment 5",
              "🔬 Experiment 6", "🚧 Wo die Annahmen enden", "Annahmen, Grenzen und bekannte Probleme", "📐 Mathematische Formulierung"]
    stellen = [text.rfind(m) for m in marken]    # die Einleitung nennt die letzten Abschnitte schon; maßgeblich ist das letzte Vorkommen
    assert all(s >= 0 for s in stellen), dict(zip(marken, stellen))
    assert stellen == sorted(stellen), sorted(zip(stellen, marken))
    for pflicht in ("erfundene Daten", "Anwendungsbeispiel", "keine Beratung"):
        assert pflicht in text
    assert "Teil des Portfolios von [Sebastian Hanisch]" in text


@pytest.mark.parametrize("family", C.FAMILIES)
@pytest.mark.parametrize("k", [C.K_MIN, C.K_MAX])
def test_matrix_familie_und_k_an_den_reglergrenzen(family, k):
    at = _fresh_app()
    at.sidebar.selectbox(key="family_sel").set_value(family)
    at.sidebar.slider(key="grid_slider").set_value(4)
    at.sidebar.slider(key="k_slider").set_value(k)
    at.run(timeout=TIMEOUT)
    assert not at.exception, (family, k, [str(e) for e in at.exception])
    assert not at.error, (family, k, [str(e.value) for e in at.error])


def test_cmax_eins_und_eck_terminals_und_gittergroesse_drei():
    at = _fresh_app()
    at.sidebar.slider(key="cmax_slider").set_value(1)
    at.sidebar.slider(key="grid_slider").set_value(3)
    at.sidebar.selectbox(key="terminals_sel").set_value("ecken")
    at.run(timeout=TIMEOUT)
    assert not at.exception and not at.error


def test_nicht_anwendbare_regler_sind_deaktiviert_statt_ausgeblendet():
    at = _fresh_app()
    at.sidebar.selectbox(key="family_sel").set_value("Hub-Netz").run(timeout=TIMEOUT)
    assert at.sidebar.slider(key="grid_slider").disabled and at.sidebar.selectbox(key="terminals_sel").disabled
    at.sidebar.selectbox(key="family_sel").set_value("Depot-Netz").run(timeout=TIMEOUT)
    assert at.sidebar.number_input(key="seed_input").disabled and at.sidebar.slider(key="cmax_slider").disabled


def test_permalink_uebernimmt_werte_und_begrenzt_sie():
    at = AppTest.from_file(APP_PATH)
    at.query_params["fam"] = "Hub-Netz"
    at.query_params["k"] = "99"
    at.query_params["term"] = "unsinn"
    at.run(timeout=TIMEOUT)
    assert not at.exception, [str(e) for e in at.exception]
    assert at.sidebar.selectbox(key="family_sel").value == "Hub-Netz"
    assert at.sidebar.slider(key="k_slider").value == C.K_MAX                   # auf die Reglergrenze begrenzt
    assert at.sidebar.selectbox(key="terminals_sel").value == "super"           # unzulässiger Wert wird verworfen


def test_probelauf_und_fluss_button_liefern_ein_verdikt():
    at = _fresh_app()
    at.sidebar.slider(key="k_slider").set_value(1)
    at.run(timeout=TIMEOUT)
    at.button(key="probe_button").click().run(timeout=TIMEOUT)
    assert not at.exception, [str(e) for e in at.exception]
    assert any(str(e.value).startswith("Probelauf:") for e in list(at.info) + list(at.success) + list(at.warning))
    at.button(key="flow_button").click().run(timeout=TIMEOUT)
    assert not at.exception, [str(e) for e in at.exception]
    assert any(str(e.value).startswith("Live, 10 Netze je Art:") for e in at.info)


def test_wert_der_ergebnisanzeige_ist_der_der_aufzaehlung():
    at = _fresh_app()
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Straßen / Zusammenhang"] == "40 / 5"
    assert metrics["Optimale Sperrmengen"].endswith("von 821")

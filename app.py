"""Wege sperren – Weg-Interdiktion exakt lösen - interaktive Konzept-Demo
Sebastian Hanisch - Operations Research und Machine Learning

Ein Führer sperrt höchstens k Straßen, der Folger fährt den kürzesten Weg im Rest; der Führer will diesen Weg so lang wie möglich machen. Zwei exakte Verfahren
(Dualisierung: ein MIP; Zeilenerzeugung (Row Generation): Master-MIP plus Dijkstra) werden gegen die Aufzählung aller Sperrmengen geprüft und gegeneinander gemessen.

Lauffähig mit: streamlit run app.py
"""
# ruff: noqa: E402  (die Hilfsimporte stehen absichtlich hinter dem ersten Aufruf von modul_frisch)
import modul_frisch

modul_frisch.aktualisieren(__file__)      # vor den Hilfsimporten: nach einem Update neu laden, bevor einzelne Namen importiert werden

import pandas as pd
import streamlit as st

import idw_algorithm as A
import idw_constants as C
import idw_evaluation as EV
import idw_netz as Z
from idw_evaluation import Settings, analyse, de_int, de_num, de_pct
from idw_layout import dunkles_design, kopf_css
from idw_presets import (
    bounds,
    init_session_state_defaults,
    load_permalink_settings,
    randomize_seed,
    sidebar_presets,
    sync_query_params,
)
from idw_visualization import build_cmax_chart, build_flow_chart, build_hist, build_network, build_ratio_chart

modul_frisch.aktualisieren(__file__)      # zweiter Aufruf: Stand der eben erst geladenen Hilfsmodule merken

st.set_page_config(page_title="Wege sperren – Sebastian Hanisch", layout="wide")

PAIRINGS = {
    "fair": "fair: beide Verfahren abgestimmt (Zeit ohne Bestimmung von U)",
    "fair_mit_vorbereitung": "fair, mit der Bestimmung von U in beiden Zeiten",
    "standard": "Standard gegen Standard (loses D = Summe aller Kosten, keine Hilfen)",
    "strohmann": "Strohmann: Zeilenerzeugung abgestimmt gegen Dualisierung mit losem D",
    "gegenlage": "Gegenlage: Zeilenerzeugung ohne Hilfen gegen Dualisierung abgestimmt",
}


@st.cache_data(show_spinner=False)
def _analysis(settings):
    return analyse(settings)


@st.cache_data(show_spinner=False)
def _tables():
    return EV.load_tables()


@st.cache_data(show_spinner=False)
def _lp_bounds(settings):
    """LP-Schranken der drei Fassungen von D auf dem aktuellen Netz (drei LPs, Bruchteile einer Sekunde)."""
    a = _analysis(settings)
    if a.k_eff == 0:
        return None
    U, _, dG = A.prepare(a.net, a.k_eff)
    out = []
    for mode, name in (("Sum", "D = Summe aller Kosten"), ("U", "D = U"), ("De", "D je Straße, mit Schranken")):
        r = A.compact_model(a.net, a.k_eff, mode, U, dG, integer=False)
        out.append(dict(name=name, schranke=float(r["lp_bound"])))
    return a.best if a.enumerated else a.compact["value"], out


def edge_name(net, e):
    u, v, c = net.edges[e]
    return f"{u}–{v}"


def edges_text(net, edges):
    return ", ".join(edge_name(net, e) for e in sorted(edges)) if edges else "keine"


# Fester Kopf: nur der Titel bleibt beim Scrollen oben (Stylesheet in idw_layout.py).
st.html(kopf_css(dunkles_design()))
with st.container(key="kopf"):
    st.title("🧩 Wege sperren – Weg-Interdiktion exakt lösen")
st.markdown(
    """
Eine Störung sperrt **höchstens k Straßen** eines Liefernetzes; das Fahrzeug nimmt danach den **kürzesten Weg** von der Quelle s zur Senke t. Der **Führer** (hier die Störung)
wählt die Sperrung so, dass dieser Weg **so lang wie möglich** wird, der **Folger** (das Fahrzeug) fährt kürzest. Beide Verfahren der Demo lösen das **exakt**: die **Dualisierung**
(ein einziges gemischt-ganzzahliges Programm) und die **Zeilenerzeugung** (Row Generation: ein Master wählt die Sperrung, Dijkstra liefert den Weg, der als neue Nebenbedingung zurückkommt).
Die Demo prüft beide gegen die Aufzählung aller Sperrmengen, wo diese klein genug ist, und misst, wann welches schneller ist.

Alle Netze und Fahrzeiten sind **erfundene Daten**; das **Anwendungsbeispiel** (Lieferverkehr unter Straßensperrungen) dient nur der Anschauung und ist **keine Beratung**.
Weiter unten: **🔬 Experimente** mit Verdikt, **🚧 Wo die Annahmen enden** und **📐 Mathematische Formulierung**.
"""
)

# erklaerseite:einfach:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/interdiktion-weg-erklaert.json, nicht von Hand ändern)
with st.expander("💬 In einfachen Worten"):
    st.markdown(
        """
Eine Störung sperrt einige Straßen eines Liefernetzes, danach fährt das Fahrzeug den kürzesten Weg, der noch übrig ist. Gesucht ist die Sperrung, nach der dieser Weg am längsten wird. Die Demo rechnet das auf zwei Arten exakt aus. Die **Dualisierung** schreibt alles in ein einziges Rechenprogramm; dafür braucht sie eine große Konstante, die gesperrte Straßen unwirksam macht, und deren Wahl bestimmt die Rechenzeit mit. Die **Zeilenerzeugung** beginnt mit einem kleinen Programm und legt Zeilen nach: Ein Routenplaner nennt die kürzeste Umleitung, und diese Strecke kommt als neue Zeile hinzu. Jede Antwort rechnet der Routenplaner nach; wo es nicht zu viele Sperrmengen sind, wird sie auch gegen das Durchprobieren aller Sperrungen geprüft. Welches Verfahren schneller ist, hängt vom Netz und von der Einstellung ab; einen klaren Sieger gibt es nicht.

[Ausführlich und verständlich erklärt, mit Fachteil](https://sebastianhanisch.net/interdiktion-weg-erklaert.html)
        """
    )
# erklaerseite:einfach:end

with st.expander("So funktioniert Weg-Interdiktion", expanded=True):
    st.markdown(
        """
1. **Sperren:** Der Führer entfernt eine Menge $X$ von höchstens $k$ Straßen (nur entfernen, nicht verlangsamen; eine Verzögerung ist ein anderes Problem).
2. **Fahren:** Der Folger nimmt im Rest den kürzesten Weg von $s$ nach $t$; seine Länge ist der **Wert** der Sperrung. Dass mehrere Wege gleich kurz sind, ändert den Wert nicht: es gibt nur einen Wert (Nullsumme), „optimistisch“ und „pessimistisch“ fallen zusammen.
3. **Optimum:** Gesucht ist die Sperrung mit dem größten Wert. Die **Aufzählung** prüft alle Mengen (Wahrheit, nur für kleine Fälle). Die **Dualisierung** macht den inneren kürzesten Weg zu Nebenbedingungen des Führers (ein MIP), die **Zeilenerzeugung** erzeugt diese Nebenbedingungen erst, wenn sie gebraucht werden.
4. **Obergrenze:** Es gibt $k+1$ kantendisjunkte Wege; jede Sperrung von $k$ Straßen lässt einen davon ganz, also ist der Wert höchstens der längste dieser Wege ($U$). $U$ ist das „große M“ der beiden Verfahren.
5. **Zulässiges k:** Gibt es nur $\\lambda$ kantendisjunkte Wege, trennen $\\lambda$ Sperrungen $s$ und $t$ (Wert unendlich); die App begrenzt $k$ auf $\\lambda - 1$ und sagt es.
        """
    )

st.caption("🔗 Die Adresszeile oben spiegelt Ihre aktuelle Konfiguration wider – einfach kopieren, um ein Szenario zu teilen.")

load_permalink_settings()
init_session_state_defaults()

with st.sidebar:
    sidebar_presets()  # Schnellstart oben, das aktive Preset ist hervorgehoben
    st.header("⚙️ Einstellungen")
    st.markdown("**Netz**")
    family = st.selectbox("Netzfamilie", C.FAMILIES, key="family_sel", format_func=C.FAMILY_LABEL.get,
                          help="Gitter mit g×g Kreuzungen, Hub-Netz mit 4 Hubs und 8 Terminals, Zufallsnetz mit 12 Knoten und 30 Straßen oder das Depot-Netz mit 7 Straßen (Handbeispiel).")
    is_grid = family == "Gitter"
    grid = st.slider("Gittergröße g", *bounds("grid_slider"), key="grid_slider", disabled=not is_grid, help="Nur für das Gitter. g×g Kreuzungen, 2g(g−1) Straßen.")
    terminals = st.selectbox("Quelle und Senke", C.TERMINALS, key="terminals_sel", format_func=C.TERMINALS_LABEL.get, disabled=not is_grid,
                             help="Nur für das Gitter. Mit Eck-Terminals gibt es nur 2 kantendisjunkte Wege: k ist dann auf 1 begrenzt.")
    cmax = st.slider("Größte Fahrzeit einer Straße cmax (Minuten)", *bounds("cmax_slider"), key="cmax_slider", disabled=family == "Depot-Netz",
                     help="Jede Straße hat eine ganzzahlige Fahrzeit von 1 bis cmax Minuten. cmax = 1: alle Straßen gleich lang.")
    st.markdown("**Sperrung**")
    k = st.slider("Höchstens k Straßen sperren", *bounds("k_slider"), key="k_slider",
                  help="Wird auf Zusammenhang − 1 begrenzt (sonst trennt eine Sperrung s und t).")
    seed = st.number_input("Zufalls-Seed der Instanz", *bounds("seed_input"), key="seed_input", step=1, disabled=family == "Depot-Netz")
    st.button("🎲 Neue Instanz generieren", width="stretch", on_click=randomize_seed, disabled=family == "Depot-Netz")

sync_query_params({"family_sel": family, "grid_slider": int(grid), "terminals_sel": terminals, "cmax_slider": int(cmax), "k_slider": int(k), "seed_input": int(seed)})

settings = Settings(family, int(grid), terminals, int(cmax), int(k), int(seed))
with st.spinner("Rechne die Aufzählung und beide Verfahren (lokal gemessen meist unter 1 Sekunde, das 6×6-Gitter mit k = 5 in zehn Läufen höchstens 0,65 Sekunden; in der Cloud nicht gemessen) …"):
    a = _analysis(settings)
tables = _tables()
net = a.net

# --- Ergebnis ------------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🎯 Ergebnis")
if a.k_eff < a.k_req:
    st.info(f"Das Netz hat nur {a.lam} kantendisjunkte Wege zwischen s und t. Mit k = {a.k_req} Sperrungen ließen sich s und t trennen (Wert unendlich); "
            f"die App rechnet deshalb mit k = {a.k_eff} (Zusammenhang − 1).")
c = a.compact
value = c["value"] if c["status"] == 0 else None
m1, m2, m3, m4 = st.columns(4)
m1.metric("Kürzester Weg ohne Sperrung", f"{a.base} min")
m2.metric("Kürzester Weg nach bester Sperrung", f"{value} min" if value is not None else "nicht bewiesen",
          delta=f"{value - a.base:+d} min gegen ohne Sperrung" if value is not None else None, delta_color="off")
m3.metric("Straßen / Zusammenhang", f"{net.E} / {a.lam}", delta=f"zulässig: k ≤ {max(a.lam - 1, 0)}", delta_color="off")
if a.enumerated:
    m4.metric("Optimale Sperrmengen", f"{de_int(a.n_opt)} von {de_int(a.n_sets)}", delta=f"{de_int(a.n_multi)} mit mehreren kürzesten Wegen", delta_color="off")
else:
    m4.metric("Sperrmengen", de_int(a.n_sets), delta="Aufzählung hier nicht möglich", delta_color="off")

if c["status"] == 0 and c["X"] is not None:
    _, path = Z.shortest_path(net, c["X"])
    st.plotly_chart(build_network(net, blocked=c["X"], path=path), width="stretch", key="net_chart")
    st.caption("Rot gestrichelt: die Straßen der besten Sperrung (die von der Dualisierung gelieferte von "
               f"{de_int(a.n_opt) if a.enumerated else 'mehreren möglichen'} optimalen Mengen); grün: ein kürzester Weg danach. Zahlen an den Straßen: Fahrminuten"
               + (" (bei mehr als 70 Straßen nicht eingeblendet)." if net.E > 70 else "."))
if a.enumerated and a.hist:
    st.plotly_chart(build_hist(a.hist, a.base, a.best), width="stretch", key="hist_chart")
    st.caption("Wie viele der Sperrmengen (logarithmische Achse) welche Weglänge erreichen; grün: das Optimum. Die meisten Sperrungen bewirken wenig.")

with st.expander("🔎 Die Zeilenerzeugung Runde für Runde (ohne Startwege, ohne Mehrfachschnitte)"):
    if a.trace:
        st.dataframe(pd.DataFrame([
            {"Runde": i + 1, "Master sperrt": edges_text(net, r["X"]), "Masterwert z (min)": int(round(r["z"])), "Kürzester Weg danach (min)": int(r["v"]),
             "Neue Nebenbedingung: Weg über": edges_text(net, r["path"]) if r["v"] < r["z"] - 1e-6 else "– (Wert erreicht, optimal)"} for i, r in enumerate(a.trace)]),
            hide_index=True, width="stretch")
        st.caption("Der Master schätzt den Wert zu hoch, solange ihm Wege fehlen; er endet, wenn der kürzeste Weg nach seiner Sperrung so lang ist wie sein eigener Wert z. "
                   "Straßen sind als Knotenpaar „u–v“ benannt (Quelle und Senke bei Gitter und Hub-Netz sind Zusatzknoten, an die nicht gesperrt wird).")
    elif a.k_eff == 0:
        st.info("Mit k = 0 gibt es nichts zu sperren.")
    else:
        st.info(f"Die Runden werden nur gezeigt, wenn die Aufzählung möglich ist (höchstens {de_int(C.ENUM_LIMIT)} Sperrmengen); dieser Fall hat {de_int(a.n_sets)}.")

# --- Kernfrage -----------------------------------------------------------------------------------------------------------------------------

st.markdown("## ❓ Kernfrage: Liefern beide exakten Verfahren dasselbe wie die Aufzählung?")
kind, text = EV.verdict_wahrheit(a)
getattr(st, kind)(text)
st.caption(f"Dualisierung (D je Straße): {a.compact['time'] * 1000:.0f} ms, Zeilenerzeugung (abgestimmt): {a.rows['time'] * 1000:.0f} ms, {a.rows['iters']} Master-Läufe. "
           "Zeiten sind Einzelläufe, kein Maß: Experiment 2 misst sie als Verteilung.")

st.markdown("---")

# --- Experiment 2: Zeit ---------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Experiment 2: Welches exakte Verfahren ist schneller?")
m2t = tables.get("m2")
if m2t:
    st.caption(f"Eingefrorene Messung: {m2t['instanzen']} Instanzen je Zelle, je Instanz der Median aus {m2t['wiederholungen']} Läufen, Zeitlimit {A.TIME_LIMIT:.0f} s. "
               "Verhältnis je Instanz = Zeit der Zeilenerzeugung ÷ Zeit der Dualisierung (unter 1: die Zeilenerzeugung ist schneller); Median [Quartile] über die Instanzen. "
               "„Abgestimmt“ heißt: die schnellste Einstellung einer eigenen Abstimmungsmessung auf anderen Netzen "
               f"(Dualisierung: {C.TUNED_COMPACT}; Zeilenerzeugung: D = {C.TUNED_ROWS[0]}, Startwege {'ja' if C.TUNED_ROWS[1] else 'nein'}, Mehrfachschnitte {'ja' if C.TUNED_ROWS[2] else 'nein'}).")
    pairing = st.radio("Paarung", list(PAIRINGS), format_func=PAIRINGS.get, key="pairing_radio", horizontal=False)
    cells = m2t["cells"]
    for cell in cells:
        cell["label"] = f"{cell['family']}{' ' + str(cell['size']) + '×' + str(cell['size']) if cell['family'] == 'Gitter' else ''}"
    st.plotly_chart(build_ratio_chart(cells, pairing), width="stretch", key="ratio_chart")
    rows = []
    for cell in cells:
        p = cell["pairs"][pairing]
        urteil = EV.verdict_pair("", p)[0]
        rows.append({"Netz": cell["label"], "k": cell["k"], "Straßen": cell["E"], "Instanzen": p["n"],
                     "Median": round(p["med"], 2) if p["med"] is not None else None, "Quartile": f"{de_num(p['q1'])} bis {de_num(p['q3'])}" if p["med"] is not None else "–",
                     "Zeilenerz. schneller in": de_pct(p["share_below_1"]) if p["med"] is not None else "–",
                     "Urteil": {"success": "Zeilenerzeugung schneller", "warning": "Dualisierung schneller", "info": "kein klarer Unterschied"}.get(urteil, "zu wenige Paare")})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    cell = EV.find_cell(tables, settings.family, settings.grid, a.k_eff)
    if cell is not None and settings.cmax == 9 and settings.terminals == "super":
        kind, text = EV.verdict_pair(f"Aktuelle Zelle ({cell['label']}, k = {cell['k']})", cell["pairs"][pairing])
        getattr(st, kind)(text)
    else:
        st.caption("Für die aktuellen Einstellungen (anderes Gitter als 5×5, k über 4, cmax unter 9, Eck-Terminals oder Depot-Netz) gibt es keine eingefrorene Zelle; der Probelauf unten misst auf kleiner Stichprobe.")
    st.markdown(f"**Probelauf auf den aktuellen Einstellungen** ({C.PROBE_INSTANCES} neue Instanzen, ein Lauf je Verfahren; Streuung groß, nur eine Stichprobe)")
    if st.button("▶ Probelauf starten (dauert je nach Netz 5 bis 60 Sekunden)", key="probe_button", disabled=a.k_eff == 0 or settings.family == "Depot-Netz"):
        with st.spinner("Messe 4 Läufe auf 6 Instanzen …"):
            st.session_state["probe"] = (settings, EV.probe_cell(Settings(**{**settings.__dict__, "k": a.k_eff})))
    probe = st.session_state.get("probe")
    if probe and probe[0] == settings:
        kind, text = EV.verdict_pair("Probelauf", probe[1]["pairs"]["fair"], min_n=min(C.PROBE_INSTANCES, probe[1]["n"]))
        getattr(st, kind)(text)
        st.caption("Zeitmessungen auf dem Rechner, der diese App ausführt; der Probelauf wird nicht gespeichert und nicht mit der eingefrorenen Messung verrechnet.")
else:
    st.warning("Die eingefrorene Messtabelle fehlt (idw_tabellen.json).")

st.markdown("---")

# --- Experiment 3: Big-M -------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Experiment 3: Wie viel macht die Wahl von D (das große M) aus?")
lpb = _lp_bounds(settings)
if lpb is not None:
    opt, bounds_list = lpb
    st.markdown("**Live auf dem aktuellen Netz:** die LP-Relaxation (Schranke, bis zu der das Verfahren den Wert ohne Ganzzahligkeit hochtreibt) für drei Fassungen von D.")
    st.dataframe(pd.DataFrame([{"Fassung von D": b["name"], "LP-Schranke (min)": round(b["schranke"], 2), "Optimum (min)": opt,
                                "Schranke ÷ Optimum": round(b["schranke"] / opt, 2) if opt else None} for b in bounds_list]), hide_index=True, width="stretch")
e3 = tables.get("e3")
if e3:
    f = e3["fassungen"]
    st.markdown(f"**Eingefroren: Gitter 5×5, k = {e3['k']}, {e3['n']} Instanzen, Median je Instanz aus 3 Läufen.**")
    st.dataframe(pd.DataFrame([{
        "Fassung von D": name, "Zeit, Median (s)": round(v["time_med"], 3), "B&B-Knoten, Median": round(v["nodes_med"], 1), "LP-Schranke ÷ Optimum, Median": round(v["lp_ratio_med"], 2),
        "Löser: nicht Status 0": v["status_not0"], "erster Lauf Status 4": v["status_first_4"], "Wert korrekt": f"{v['correct']} von {v['n']}",
        "größte Abweichung Löserwert gegen Dijkstra": f"{v['dev_max']:.1e}" if v["dev_max"] is not None else "–"} for name, v in f.items()]), hide_index=True, width="stretch")
    ff = e3["fehlerfinder"]
    st.markdown(f"**Zu kleines D (Fehlerfinder):** mit D = U − 1 liefert der Löser in {ff['U-1']['solver_zu_wenig']} von {ff['U-1']['n']} Instanzen einen zu kleinen Zielwert, "
                f"mit D = U ÷ 2 in {ff['U//2']['solver_zu_wenig']} von {ff['U//2']['n']}; die gelieferte Sperrmenge war dabei in {ff['U-1']['menge_nicht_optimal']} bzw. "
                f"{ff['U//2']['menge_nicht_optimal']} Fällen nicht optimal. Ein Prüfer, der nur den Zielwert des Lösers liest, sähe nur den kleineren Wert; Dijkstra auf der Sperrmenge deckt nur einen Teil davon auf; den Rest zeigt erst der Vergleich mit der Aufzählung.")
    kind, text = EV.verdict_big_m(f)
    getattr(st, kind)(text)
else:
    st.warning("Die eingefrorene Messtabelle fehlt (idw_tabellen.json).")

st.markdown("---")

# --- Experiment 4: Kostenskala --------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Experiment 4: Wie viele optimale Sperrungen gibt es, und wie viele kürzeste Wege?")
e4 = tables.get("e4")
if e4:
    k4 = st.radio("Budget k der Tabelle", [1, 2, 3, 4], index=max(0, min(a.k_eff, 4) - 1) if a.k_eff else 1, horizontal=True, key="e4_k")
    rows4 = [r for r in e4["cells"] if r["k"] == k4]
    st.caption(f"Eingefroren: Gitter 5×5 (40 Straßen), {e4['n_inst']} Instanzen, Kosten 1 bis cmax, alle Sperrmengen aufgezählt; gepoolt über die Instanzen "
               "(Zähler: optimale Sperrmengen, Nenner: alle Mengen mit höchstens k Straßen). Was wächst, ist die Zahl der Gleichstände, nicht der Wert.")
    st.plotly_chart(build_cmax_chart(rows4), width="stretch", key="cmax_chart")
    st.dataframe(pd.DataFrame([{"cmax": r["cmax"], "Sperrmengen (alle Instanzen)": de_int(r["n_sets"]), "optimal": de_int(r["n_opt"]),
                                "davon mit mehreren kürzesten Wegen": de_int(r["n_multi"]), "Instanzen mit genau einer optimalen Menge": r["n_unique"],
                                "Instanzen, in denen jede Menge optimal ist": r["n_all_opt"]} for r in rows4]), hide_index=True, width="stretch")
    kind, text = EV.verdict_kostenskala(rows4)
    getattr(st, kind)(text)
else:
    st.warning("Die eingefrorene Messtabelle fehlt (idw_tabellen.json).")

st.markdown("---")

# --- Experiment 5: Max-Fluss ---------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Experiment 5: Liegt der beste Angriff auf einen Fluss immer in einem Schnitt kleinster Kapazität?")
st.caption("Anderes Problem, gleiche Sorte: Hier sperrt der Angriff höchstens k Bögen eines gerichteten Netzes (8 Knoten, 20 Bögen), um den **größten Fluss** von s nach t zu **minimieren** (min-max). "
           "Die Schnittformel und das MIP nach Wood werden gegen die Aufzählung aller Bogenmengen geprüft; A ist der Anteil der Netze, in denen ein bester Angriff nur Bögen eines Min-Kapazitäts-Schnittes nutzt.")
e5 = tables.get("e5")
if e5:
    names = list(e5["arten"])
    sums = [{int(k_): v for k_, v in e5["arten"][n_]["zusammenfassung"].items()} for n_ in names]
    st.plotly_chart(build_flow_chart({n_: s_ for n_, s_ in zip(names, sums)}), width="stretch", key="flow_chart")
    st.dataframe(pd.DataFrame([{"Kapazitäten": n_, "k": k_, "Netze": v["n"], "A": de_pct(v["A"]), "Netze mit A = 0": v["n_A0"],
                                "L (nur Netze mit A = 0)": de_pct(v["L"]) if v["L"] is not None else "–", "Optimum 0 (Fluss getrennt)": de_pct(v["share_zero"]),
                                "Abweichung Formel / MIP gegen Aufzählung": f"{v['dev_formula']} / {v['dev_mip']}"}
                               for n_, s_ in zip(names, sums) for k_, v in s_.items()]), hide_index=True, width="stretch")
    kind, text = EV.verdict_fluss(tuple(sums), names[0], names[1])
    getattr(st, kind)(text)
    st.caption(f"{e5['netze']} Netze je Kapazitätsart, {e5['pruefungen']} Prüfungen, {e5['fehler']} Abweichungen. A wird nur auf Netzen gezählt, in denen der Angriff vorkommt; L ist die mittlere Lücke "
               "(Fluss im besten Angriff innerhalb eines Min-Schnitts minus Optimum) geteilt durch den Fluss ohne Angriff, nur über Netze mit A = 0.")
st.markdown(f"**Live:** {C.FLOW_LIVE_NETS} neue Netze je Kapazitätsart, k bis {C.FLOW_LIVE_K_MAX}, ohne MIP (Aufzählung gegen Schnittformel), Zufalls-Seed der Reihe aus der Seitenleiste.")
if st.button("▶ Neue Netze rechnen (etwa 2 bis 10 Sekunden)", key="flow_button"):
    with st.spinner("Rechne 2 × 10 Netze …"):
        ks = tuple(range(1, C.FLOW_LIVE_K_MAX + 1))
        live = []
        for name_, capmax_, off in (("Einheit", 1, 0), ("Kapazität 1 bis 10", 10, 500000)):
            rws = EV.flow_rows(capmax_, 7_000_000 + off + int(seed) * 100, C.FLOW_LIVE_NETS, ks, with_mip=False)
            live.append((name_, EV.flow_summary(rws, ks)))
        st.session_state["flow_live"] = (int(seed), live)
fl = st.session_state.get("flow_live")
if fl and fl[0] == int(seed):
    kind, text = EV.verdict_fluss(tuple(s_ for _, s_ in fl[1]), fl[1][0][0], fl[1][1][0])
    getattr(st, kind)("Live, 10 Netze je Art: " + text)

st.markdown("---")

# --- Experiment 6: hohes k ----------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Experiment 6: Was passiert bei großem k und größeren Gittern?")
m3t = tables.get("m3")
if m3t:
    st.caption(f"Eingefroren: Gitter 6×6 bis 8×8 (60 bis 112 Straßen), {m3t['instanzen']} Instanzen je Zelle, Zeitlimit {m3t['zeitlimit']:.0f} s. Hier ist keine Aufzählung möglich; geprüft wird mit Dijkstra auf der "
               "gelieferten Sperrmenge und durch Gleichheit der Werte aller Verfahren. Die Dualisierung mit D = U ist die einfache, D je Straße die abgestimmte Fassung.")
    st.dataframe(pd.DataFrame([{
        "Gitter": f"{r['size']}×{r['size']}", "Straßen": r["E"], "k": r["k"], "Instanzen": r["n"], "ungelöst (U / De / Zeilenerz.)": f"{r['unges']['U']} / {r['unges']['De']} / {r['unges']['rt']}",
        "Zeit Dualisierung D = U (s)": round(r["time"]["U"]["med"], 2) if r["time"]["U"]["med"] is not None else None,
        "Zeit Dualisierung D je Straße (s)": round(r["time"]["De"]["med"], 2) if r["time"]["De"]["med"] is not None else None,
        "Zeit Zeilenerzeugung (s)": round(r["time"]["rt"]["med"], 2) if r["time"]["rt"]["med"] is not None else None,
        "Zeilenerz. ÷ Dualisierung (D je Straße), Median [Quartile]": (f"{de_num(r['pairs']['zeilen_gegen_De']['med'])} [{de_num(r['pairs']['zeilen_gegen_De']['q1'])}; {de_num(r['pairs']['zeilen_gegen_De']['q3'])}]"
                                                                        if r["pairs"]["zeilen_gegen_De"]["med"] is not None else "–"),
        "D je Straße ÷ D = U, Median": de_num(r["pairs"]["De_gegen_U"]["med"]) if r["pairs"]["De_gegen_U"]["med"] is not None else "–"} for r in m3t["cells"]]),
        hide_index=True, width="stretch")
    kind, text = EV.verdict_hohes_k(m3t["cells"])
    getattr(st, kind)(text)
else:
    st.warning("Die eingefrorene Messtabelle fehlt (idw_tabellen.json).")

st.markdown("---")

# --- Grenzen -------------------------------------------------------------------------------------------------------------------------------

st.subheader("🚧 Wo die Annahmen enden")
st.markdown(
    """
| Annahme | Was passiert, wenn sie verletzt ist | Wer setzt an |
|---|---|---|
| **Es wird entfernt, nicht verzögert.** | Wenn eine Sperrung die Fahrzeit nur um einen Zuschlag erhöht, ist es ein anderes Problem; mit einem Zuschlag von mindestens $U$ ist es dasselbe wie Entfernen (am Depot-Netz getestet, als Satz beweisbar), mit einem kleinen kann es anders sein. | Verzögerung: ein anderes Stück der Linie |
| **$k$ liegt unter dem Zusammenhang.** | Sonst trennt eine Menge $s$ und $t$, der Wert ist unendlich: die App begrenzt $k$ (Eck-Terminals: nur $k = 1$). | – |
| **Die Netze sind klein.** | Gemessen sind Gitter bis 8×8, das Hub-Netz mit 22 und das Zufallsnetz mit 30 Straßen. Aussagen über Zeiten gelten nur für diese Familien und diesen Rechner; andere Netze (Straßennetze mit tausenden Kanten) sind nicht gemessen. | – |
| **Der Führer kennt das Netz und die Fahrzeiten genau.** | Bei unsicheren Fahrzeiten ist der Wert der Sperrung eine Verteilung, nicht eine Zahl. | Robustheit und Stochastik: andere Demos |
| **Die Schranke $U$ kostet Rechenzeit.** | Sie braucht einen Min-Kosten-Fluss; in den Zeiten oben ist sie in der Paarung „mit Bestimmung von U“ eingerechnet. | – |
"""
)

with st.expander("⚠️ Annahmen, Grenzen und bekannte Probleme"):
    st.markdown(
        """
* **Erfundene Daten:** Netze, Fahrzeiten und Seeds sind erfunden; das Beispiel Lieferverkehr ist ein Anwendungsbild, keine Aussage über reale Straßen.
* **Zeiten sind Verteilungen**, gemessen auf einem Entwicklungsrechner mit Fremdlast; auf der Streamlit Community Cloud können die Zeiten abweichen (dort nicht gemessen). Deterministisch sind nur die Zählungen (Sperrmengen, optimale Mengen, Optima). Kein Test prüft Sekunden.
* **Der Löser (HiGHS über SciPy)** meldet „Status 0“ auch dann, wenn der Zielwert um Toleranzen vom ganzzahligen Wert abweicht (in Experiment 3 bis zu 2,9·10⁻⁶). Deshalb zählt der Wert, den Dijkstra auf der gelieferten Sperrmenge bestimmt, nicht der Zielwert des Lösers. Status 4 (numerisch) wird einmal ohne Presolve wiederholt und mitgezählt.
* **„Abgestimmt“** heißt: auf eigenen Abstimmungsnetzen die schnellste von drei (Dualisierung) bzw. acht (Zeilenerzeugung) Einstellungen; die Abstimmung kann auf anderen Netzen anders ausfallen. Die Paarungen „Standard“, „Strohmann“ und „Gegenlage“ zeigen, wie stark das Urteil von der Wahl abhängt.
* **Zufallsnetz:** In der App hängt das Netz nicht von k ab; in den Messzellen wird es je k so gezogen, dass der Zusammenhang mindestens k + 1 ist. Gleiche Seeds geben also nicht dieselben Netze.
* **Zeilen** der MIPs sind eine Modellgröße, kein Aufwandsmaß; verglichen werden Zeiten, B&B-Knoten und Master-Läufe je für sich.
* **Literatur** (gelesene Stellen, Einzelheiten in der README): Israeli und Wood 2002 zur Dualisierung und zur Benders-Zerlegung bei Weg-Interdiktion (die Zeilenerzeugung hier ist eine vereinfachte Fassung davon); Bar-Noy, Khuller und Schieber 1995 (NP-vollständig, wenn $k$ Teil der Eingabe ist, selbst bei Länge 1 je Straße); Khachiyan u. a., DIMACS-Bericht 2007-02 (den größtmöglichen Abstand mit einem Faktor unter 2 anzunähern ist NP-schwer); Wood 1993 zur Fluss-Interdiktion.
        """
    )

st.markdown("---")

with st.expander("📐 Mathematische Formulierung"):
    # erklaerseite:lesehilfe:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/interdiktion-weg-erklaert.json, nicht von Hand ändern)
    st.markdown(
        r"""
**Lesehilfe.** Gegeben sind ein Netz mit Fahrzeiten, eine Quelle, eine Senke und ein Budget für Sperrungen. Gesucht ist die Sperrung, nach der der kürzeste Weg am längsten ist.

| Symbol | Bedeutung |
|---|---|
| $G = (V, E)$ | Netz mit Knoten $V$ und Straßen $E$ |
| $c_e$ | Fahrzeit der Straße $e$ (ganzzahlig) |
| $s$, $t$ | Quelle und Senke |
| $k$ | Budget: höchstens $k$ Straßen werden gesperrt |
| $x_e$ | 1, wenn Straße $e$ gesperrt ist, sonst 0 |
| $\mathcal{P}(x)$ | Menge der $s$-$t$-Wege ohne gesperrte Straßen |
| $L(P)$ | Länge des Weges $P$ (Summe der Fahrzeiten) |
| $\pi_v$ | Potenzial (Dualvariable des kürzesten-Weg-Programms) im Knoten $v$ |
| $D_e$, $D$ | große Konstante (Big-M), die gesperrte Straßen unwirksam macht |
| $\mathrm{dist}_s(u)$ | kürzester Abstand von $s$ nach $u$ im ungesperrten Netz |
| $U$ | Obergrenze für den Wert: Länge des längsten von $k+1$ kantendisjunkten billigsten Wegen |
| $\mathcal{P}'$, $z$ | Zeilenerzeugung: bisher erzeugte Wege und die kleinste Länge unter ihnen (Zielgröße des Masters) |
| $u_e$, $\mathcal{C}$, $u(C)$ | Max-Fluss: Kapazität der Straße $e$, Menge der Schnitte, Kapazität eines Schnitts $C$ |

[Schritt für Schritt erklärt, mit Herleitung und Literatur](https://sebastianhanisch.net/interdiktion-weg-erklaert.html#fachleute)
        """
    )
    # erklaerseite:lesehilfe:end
    st.markdown(
        r"""
**Problem.** Netz $G = (V, E)$ mit Fahrzeiten $c_e \in \mathbb{N}$, Quelle $s$, Senke $t$, Budget $k$. Der Führer wählt $x \in \{0,1\}^E$ ($x_e = 1$: Straße gesperrt), der Folger den kürzesten Weg im Rest.
        """
    )
    st.markdown("Zweistufig (max-min):")
    st.markdown(r"$$\max_{x \in \{0,1\}^E,\ \sum_e x_e \le k}\ \ \min_{P \in \mathcal{P}(x)} \ \sum_{e \in P} c_e$$")
    st.markdown(r"wobei $\mathcal{P}(x)$ die $s$-$t$-Wege ohne gesperrte Straßen sind. Der Wert hängt nur von der Weglänge ab, nicht davon, welchen von mehreren gleich kurzen Wegen der Folger wählt: optimistisch gleich pessimistisch.")
    st.markdown(r"**Dualisierung (ein MIP).** Der innere kürzeste Weg ist ein LP; sein Dual (Potenziale $\pi$) ersetzt ihn, gesperrte Straßen bekommen den Zuschlag $D_e$:")
    st.markdown(r"$$\max\ \pi_t$$")
    st.markdown(r"$$\pi_v - \pi_u \le c_e + D_e\, x_e \qquad \text{für jede Straße } e = \{u,v\} \text{ in beiden Richtungen}$$")
    st.markdown(r"$$\pi_s = 0, \qquad \sum_{e} x_e \le k, \qquad x \in \{0,1\}^E$$")
    st.markdown(r"$D_e$ muss so groß sein, dass eine gesperrte Straße nie bindet. Die Fassung „D je Straße“ setzt je Fahrtrichtung $u \to v$ den Wert $D_e = \max\{0,\ U - \min(\mathrm{dist}_s(u), U) - c_e\}$ und beschränkt die Potenziale auf $\min(\mathrm{dist}_s(u), U) \le \pi_u \le U$; dann ist $\pi_v - \pi_u \le c_e + D_e$ für gesperrte Straßen immer erfüllt. Das lose $D = \sum_e c_e$ ist gültig, aber schwach.")
    st.markdown(r"**Schranke $U$.** Es gibt $k+1$ kantendisjunkte $s$-$t$-Wege (Min-Kosten-Fluss). Jede Sperrung von höchstens $k$ Straßen lässt einen von ihnen unversehrt, also gilt")
    st.markdown(r"$$\text{Optimum} \le U := \max\{\,L(P_1), \dots, L(P_{k+1})\,\}.$$")
    st.markdown(r"**Zeilenerzeugung.** Der Master kennt eine Menge $\mathcal{P}'$ von Wegen und maximiert die kleinste Länge unter ihnen:")
    st.markdown(r"$$\max\ z \qquad z \le \bar L(P) + (D - \bar L(P))\sum_{e \in P} x_e \quad \forall P \in \mathcal{P}', \qquad 0 \le z \le D, \quad \sum_e x_e \le k$$")
    st.markdown(r"mit $\bar L(P) = \min\{L(P), D\}$. Das Minimum ist nötig: Mit Mehrfachschnitten kann ein Weg länger als $D = U$ sein, und ohne das Minimum schnitte seine Zeile zulässige Sperrungen ab.")
    st.markdown(r"Ist die Länge des kürzesten Weges nach der Sperrung des Masters kleiner als sein $z$, kommt dieser Weg als neue Zeile dazu, sonst ist die Sperrung optimal. Mit „Mehrfachschnitten“ kommen zusätzlich die kürzesten Wege nach der Sperrung jeder weiteren Straße des gefundenen Weges dazu.")
    st.markdown(r"**Max-Fluss (Experiment 5).** Mit Kapazitäten $u_e$ und der Schnittmenge $\mathcal{C}$ gilt für den besten Angriff mit $k$ Bögen")
    st.markdown(r"$$\min_{X,\ |X| \le k}\ \mathrm{maxflow}(G - X) \;=\; \min_{C \in \mathcal{C}} \Big( u(C) - \text{Summe der } k \text{ größten } u_e,\ e \in C \Big).$$")
    st.markdown("Der beste Angriff liegt also in **einem** Schnitt, aber nicht notwendig in einem Schnitt kleinster Kapazität.")

st.markdown("---")
st.caption(
    "Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – "
    "Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). "
    "Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html)."
)

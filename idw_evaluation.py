"""Auswertung: Szenario berechnen (Aufzählung, beide Verfahren, Prüfer), Messreihen zusammenfassen, Verdikte als reine Funktionen.

Jedes Verdikt ist `verdict_*(...) -> (Art, Text)`; die App ruft `getattr(st, Art)(Text)`. Jede Zahl im Text kommt aus der Rechnung oder der eingefrorenen Tabelle."""

import json
from dataclasses import dataclass, field
from math import comb

import numpy as np

import idw_algorithm as A
import idw_constants as C
import idw_fluss as F
import idw_netz as Z

LIVE_TIME_LIMIT = 10.0


@dataclass(frozen=True)
class Settings:
    family: str = "Gitter"
    grid: int = C.DEFAULT_GRID
    terminals: str = "super"
    cmax: int = C.DEFAULT_CMAX
    k: int = C.DEFAULT_K
    seed: int = C.DEFAULT_SEED


@dataclass
class Analysis:
    settings: Settings
    net: Z.Net
    lam: int
    k_req: int
    k_eff: int
    base: int                      # kürzester Weg ohne Sperrung (Minuten)
    n_sets: int                    # Zahl der Sperrmengen mit höchstens k_eff Straßen
    enumerated: bool
    best: int | None = None        # Optimum nach Aufzählung (Wahrheit)
    n_opt: int | None = None
    n_multi: int | None = None     # optimale Mengen mit mindestens zwei kürzesten Wegen (Bogenfolgen)
    opt_sets: list = field(default_factory=list)   # die ersten optimalen Mengen (höchstens 50)
    hist: dict = field(default_factory=dict)       # Wert -> Zahl der Sperrmengen
    U: int | None = None
    compact: dict | None = None    # Dualisierung D je Bogen
    rows: dict | None = None       # Zeilenerzeugung (abgestimmt)
    trace: list = field(default_factory=list)      # Runden der Zeilenerzeugung ohne Startwege und ohne Mehrfachschnitte
    trace_result: dict | None = None
    dist_ok: bool | None = None    # Dijkstra auf den gelieferten Mengen bestätigt die Werte


def de_int(n):
    """Ganzzahl mit Leerzeichen als Tausendertrenner: 102091 -> '102 091'."""
    return f"{int(n):,}".replace(",", " ")


def de_num(x, nd=2):
    """Zahl mit Dezimalkomma."""
    return f"{x:.{nd}f}".replace(".", ",")


def de_pct(x, nd=0):
    """Anteil 0..1 als Prozentangabe mit Dezimalkomma."""
    return de_num(100 * x, nd) + " %"


def count_sets(E, k):
    return sum(comb(E, i) for i in range(k + 1))


def build_net(s: Settings):
    """Netz der Einstellungen. Zufallsnetz: Wunsch-Zusammenhang K_MAX + 1, damit das Netz nicht von k abhängt."""
    want = C.K_MAX if s.family == "Zufallsnetz" else s.k
    return Z.make_net(s.family, s.seed, s.grid, s.cmax, want, s.terminals)


def clamp_k(net, k_req):
    """(Zusammenhang, zulässiges k): k wird auf Zusammenhang - 1 begrenzt (sonst trennt eine Sperrung und der Wert wäre unendlich)."""
    lam = Z.edge_conn(net)
    return lam, max(0, min(k_req, lam - 1))


def analyse(s: Settings, with_trace=True) -> Analysis:
    """Alles, was die Standardansicht zeigt: Aufzählung (falls höchstens ENUM_LIMIT Mengen), beide Verfahren, Dijkstra-Prüfer, Runden ohne Startwege."""
    net = build_net(s)
    lam, k = clamp_k(net, s.k)
    base = Z.sp_length(net)
    a = Analysis(s, net, lam, s.k, k, base, count_sets(net.E, k), False)
    if a.n_sets <= C.ENUM_LIMIT:
        e = A.enum_optimum(net, k)
        a.enumerated, a.best, a.n_opt = True, e["best"], e["n_opt"]
        a.opt_sets = e["opt_sets"][:50]
        vals, cnts = np.unique(e["values"], return_counts=True)
        a.hist = {int(v): int(c) for v, c in zip(vals, cnts)}
        a.n_multi = int((A.count_shortest_paths(net, e["dist"], e["blocked"], e["opt_idx"]) >= 2).sum())
    prep = A.prepare(net, k)
    a.U = prep[0]
    U, paths, dG = prep
    a.compact = A.compact_model(net, k, C.TUNED_COMPACT, U, dG, time_limit=LIVE_TIME_LIMIT)
    Dm, ini, mu = C.TUNED_ROWS
    a.rows = A.row_generation(net, k, U if Dm == "U" else net.total_cost(), paths if ini else (), bool(mu), time_limit=LIVE_TIME_LIMIT)
    if with_trace and a.enumerated:                       # Runden ohne Startwege nur dort, wo die Rechnung klein bleibt (sonst viele Master-Läufe)
        a.trace = []
        a.trace_result = A.row_generation(net, k, U, (), False, time_limit=LIVE_TIME_LIMIT, trace=a.trace)
    a.dist_ok = all(r["status"] != 0 or abs(r["value"] - r["solver_value"]) < 1e-4 for r in (a.compact, a.rows))   # der Zielwert des Lösers = Dijkstra auf der Menge
    return a


# ---------------------------------------------------------------- Probelauf (Experiment E2, live)

def probe_cell(s: Settings, n=C.PROBE_INSTANCES):
    """Kleiner Zeitvergleich auf der Zelle der Einstellungen: n Instanzen, je eine Wiederholung, vier Läufe. Rückgabe das Zellen-Wörterbuch von measure_cell."""
    import idw_messung as M

    want_k = max(1, min(s.k, C.PROBE_MAX_K))
    size = s.grid if s.family == "Gitter" else 0
    return M.measure_cell(s.family, size, want_k, n, 9900001, C.TUNED_COMPACT, C.TUNED_ROWS, reps=1, cmax=s.cmax, terminals=s.terminals,
                          time_limit=LIVE_TIME_LIMIT)


# ---------------------------------------------------------------- Kostenskala (Experiment E4)

def kostenskala_zelle(k, cmax, seeds, size=5):
    """Gitter size x size (Quelle links, Senke rechts), Kosten 1..cmax, Mengen mit höchstens k Straßen, über die gegebenen Zufalls-Seeds gepoolt.
    Zähler und Nenner: n_opt = Zahl optimaler Sperrmengen, n_multi = davon mit mindestens zwei kürzesten Wegen, n_sets = alle Mengen. Je Instanz: Wert ohne Sperrung, Optimum."""
    rows = []
    for seed in seeds:
        net = Z.grid_net(size, seed, cmax)
        e = A.enum_optimum(net, k)
        multi = int((A.count_shortest_paths(net, e["dist"], e["blocked"], e["opt_idx"]) >= 2).sum())
        rows.append(dict(seed=int(seed), base=Z.sp_length(net), best=int(e["best"]), n_sets=int(e["n_sets"]), n_opt=int(e["n_opt"]), n_multi=multi))
    tot = lambda key: int(sum(r[key] for r in rows))  # noqa: E731
    return dict(k=k, cmax=cmax, n_inst=len(rows), n_sets=tot("n_sets"), n_opt=tot("n_opt"), n_multi=tot("n_multi"),
                sum_best=tot("best"), sum_base=tot("base"), n_unique=sum(1 for r in rows if r["n_opt"] == 1),
                n_all_opt=sum(1 for r in rows if r["n_opt"] == r["n_sets"]))


# ---------------------------------------------------------------- Reiter Max-Fluss (Experiment E5)

def flow_rows(capmax, base, n_nets, ks, with_mip=True, with_enum=True):
    """Je Netz alle Größen (analyse_net); Netz i hat den Zufalls-Seed base + i."""
    out = []
    for i in range(n_nets):
        fn = F.build_flow_net(i, capmax, base)
        out.append(F.analyse_net(fn, ks, with_mip, with_enum))
    return out


def flow_summary(rows, ks):
    """Je k: n, A (Anteil, bester Angriff in einem Min-Kapazitäts-Schnitt), Zahl der Netze mit A = 0, L (mittlere Lücke (VA - Optimum) ÷ F0 über die Netze mit A = 0),
    Abweichungen von Schnittformel und MIP gegen die Aufzählung, Anteil der Netze mit Optimum 0, A nur für k < kc (kleinste Bogenzahl eines Schnittes)."""
    out = {}
    for k in ks:
        rs = [(r, r["k"][k]) for r in rows]
        bad = [(r, x) for r, x in rs if not x["A"]]
        sub = [(r, x) for r, x in rs if k < r["kc"]]
        out[k] = dict(
            n=len(rs), A=sum(x["A"] for _, x in rs) / len(rs), n_A0=len(bad),
            L=(sum((x["VA"] - x["best"]) / r["F0"] for r, x in bad) / len(bad)) if bad else None,
            dev_formula=sum(int(x["formula"] != x["best"]) for _, x in rs),
            dev_mip=sum(int(x.get("mip") is None or abs(x["mip"] - x["best"]) > 1e-4) for _, x in rs) if rs and "mip" in rs[0][1] else None,
            share_zero=sum(int(x["best"] == 0) for _, x in rs) / len(rs),
            n_sub=len(sub), A_sub=(sum(x["A"] for _, x in sub) / len(sub)) if sub else None,
        )
    return out


# ---------------------------------------------------------------- Tabelle laden

def load_tables():
    if not C.TABLE_FILE.exists():
        return {}
    return json.loads(C.TABLE_FILE.read_text(encoding="utf-8"))


def find_cell(tables, family, size, k):
    """Zelle der eingefrorenen Messung M2 (Gitter 5×5 / Hub-Netz / Zufallsnetz, k = 1 bis 4) oder None."""
    for cell in tables.get("m2", {}).get("cells", []):
        if cell["family"] == family and cell["k"] == k and (family != "Gitter" or cell["size"] == size):
            return cell
    return None


# ---------------------------------------------------------------- Verdikte (reine Funktionen)

def verdict_wahrheit(a: Analysis):
    """Experiment E1: stimmen Aufzählung, Dualisierung und Zeilenerzeugung überein?"""
    c, r = a.compact, a.rows
    if a.k_eff == 0:
        return "info", f"Mit Zusammenhang {a.lam} lässt sich keine Straße sperren, ohne s und t zu trennen: der Wert bleibt {a.base} Minuten (k = 0)."
    if c["status"] != 0 or r["status"] != 0:
        return "warning", ("Mindestens ein Löser hat nicht bewiesen optimal geendet (Status Dualisierung "
                           f"{c['status']}, Zeilenerzeugung {r['status']}); der Wert ist dann nicht belegt.")
    vc, vr = c["value"], r["value"]
    if not a.enumerated:
        text = (f"Aufzählung nicht möglich ({de_int(a.n_sets)} Sperrmengen, Grenze {de_int(C.ENUM_LIMIT)}). Dualisierung {vc} und Zeilenerzeugung {vr} Minuten, "
                "jeweils mit Dijkstra auf der gelieferten Sperrmenge nachgerechnet; ein zweites, unabhängiges Verfahren fehlt hier.")
        return ("success" if vc == vr else "error"), text
    if not (a.best == vc == vr):
        return "error", f"Abweichung: Aufzählung {a.best}, Dualisierung {vc}, Zeilenerzeugung {vr} Minuten."
    if a.best == a.base:
        return "info", (f"Alle drei Wege liefern {a.best} Minuten, genau den Wert ohne Sperrung: Jede der {de_int(a.n_opt)} von {de_int(a.n_sets)} Sperrmengen ist optimal, "
                        "das Sperren hat in diesem Netz keine Wirkung.")
    return "success", (f"Alle drei Wege liefern {a.best} Minuten (ohne Sperrung {a.base}). {de_int(a.n_opt)} von {de_int(a.n_sets)} Sperrmengen sind optimal; "
                       f"{de_int(a.n_multi)} davon lassen mehrere kürzeste Wege zu, der Wert ist davon unabhängig.")


def verdict_pair(label, st, min_n=12):
    """Experiment E2: Median Zeitverhältnis (Zeilenerzeugung ÷ Dualisierung) [Quartile] und Anteil Instanzen mit Verhältnis unter 1. Gleichstand, wenn die Quartile 1 umschließen."""
    if st["n"] < min_n or st["med"] is None:
        return "warning", f"{label}: zu wenige gelöste Paare ({st['n']}, nötig {min_n}); kein Urteil."
    med, q1, q3 = st["med"], st["q1"], st["q3"]
    body = f"Median Zeitverhältnis {de_num(med)} [{de_num(q1)}; {de_num(q3)}], Zeilenerzeugung schneller in {de_pct(st['share_below_1'])} der {st['n']} Instanzen"
    if q3 < 1:
        return "success", f"{label}: {body}. Auch das obere Quartil liegt unter 1: die Zeilenerzeugung ist in dieser Zelle klar schneller."
    if q1 > 1:
        return "warning", f"{label}: {body}. Auch das untere Quartil liegt über 1: die Dualisierung ist in dieser Zelle klar schneller."
    return "info", f"{label}: {body}. Die Quartile umschließen 1: kein klarer Unterschied (die Instanzen streuen um 1)."


def verdict_big_m(rows):
    """Experiment E3: Zusammenfassung der D-Fassungen (eingefroren). rows: dict Fassung -> dict(time_med, nodes_med, ...)."""
    s, u, e = rows["Sum"], rows["U"], rows["De"]
    return "info", (f"Gitter 5×5, k = 4, {s['n']} Instanzen: Knoten im Median {de_num(s['nodes_med'], 1)} (D = Summe), {de_num(u['nodes_med'], 1)} (D = U), "
                    f"{de_num(e['nodes_med'], 1)} (D je Bogen); Zeit im Median {de_num(s['time_med'], 3)} s, {de_num(u['time_med'], 3)} s, {de_num(e['time_med'], 3)} s.")


def verdict_kostenskala(rows):
    """Experiment E4: rows = Liste von Zellen (kostenskala_zelle) aufsteigend nach cmax, gleiches k."""
    first, last = rows[0], rows[-1]
    share = last["n_multi"] / last["n_opt"] if last["n_opt"] else 0.0
    text = (f"cmax = {first['cmax']}: {de_int(first['n_opt'])} von {de_int(first['n_sets'])} Sperrmengen optimal (alle: {first['n_all_opt']} von {first['n_inst']} Instanzen). "
            f"cmax = {last['cmax']}: {de_int(last['n_opt'])} von {de_int(last['n_sets'])} optimal, davon {de_pct(share)} mit mehreren kürzesten Wegen "
            f"(gepoolt über {last['n_inst']} Instanzen, k = {last['k']}). Der Wert bleibt davon unberührt: optimistisch und pessimistisch sind gleich (Nullsumme); "
            "nur die Menge und der Weg können verschieden sein.")
    return "info", text


def verdict_hohes_k(cells):
    """Experiment 6: eingefrorene Zellen (Gitter 6x6 bis 8x8, k 3 bis 7). Je Zelle Verhältnis Zeilenerzeugung ÷ Dualisierung (D je Straße) als Median [Quartile];
    gezählt wird, in wie vielen Zellen das obere Quartil unter 1 liegt (klar schneller), die Quartile 1 umschließen oder das untere Quartil über 1 liegt."""
    usable = [c for c in cells if c["pairs"]["zeilen_gegen_De"]["med"] is not None]
    if not usable:
        return "warning", "Keine Zelle mit gelösten Paaren; kein Urteil."
    p = [c["pairs"]["zeilen_gegen_De"] for c in usable]
    clear_fast = sum(1 for x in p if x["q3"] < 1)
    clear_slow = sum(1 for x in p if x["q1"] > 1)
    tie = len(p) - clear_fast - clear_slow
    meds = [x["med"] for x in p]
    unsolved = sum(sum(c["unges"].values()) for c in cells)
    de_faster = sum(1 for c in usable if c["pairs"]["De_gegen_U"]["med"] is not None and c["pairs"]["De_gegen_U"]["med"] < 1)
    text = (f"In {clear_fast} von {len(p)} Zellen liegt auch das obere Quartil des Zeitverhältnisses (Zeilenerzeugung ÷ Dualisierung mit D je Straße) unter 1, "
            f"in {tie} umschließen die Quartile 1, in {clear_slow} liegt auch das untere Quartil über 1. Die Mediane der Zellen reichen von {de_num(min(meds))} bis {de_num(max(meds))}. "
            f"Ungelöste Läufe innerhalb des Zeitlimits: {unsolved}. D je Straße hat einen Median unter dem von D = U in {de_faster} von {len(usable)} Zellen.")
    if clear_fast == len(p):
        return "success", text + " Bei dieser Netzfamilie und diesen Zellen ist die Zeilenerzeugung durchgehend schneller."
    if clear_slow == len(p):
        return "warning", text + " Bei dieser Netzfamilie und diesen Zellen ist die Dualisierung durchgehend schneller."
    return "info", text


def verdict_fluss(summary, label_unit, label_cap):
    """Experiment E5: summary je Kapazitätsart: dict k -> flow_summary-Zeile. A je k und Lücke L (nur über die Netze mit A = 0, Zahl und Nenner genannt)."""
    def line(label, sm):
        a = ", ".join(f"k = {k}: {de_pct(v['A'])}" for k, v in sm.items())
        bad = [(k, v) for k, v in sm.items() if v["L"] is not None]
        l_text = ""
        if bad:
            parts = ", ".join(f"k = {k}: {v['n_A0']} von {v['n']} Netzen, Fluss im Mittel um {de_pct(v['L'], 1)} des Ausgangsflusses höher als beim Optimum" for k, v in bad)
            l_text = f" In den Netzen, in denen der beste Angriff nicht in einem Min-Kapazitäts-Schnitt liegt (A = 0): {parts}."
        return f"{label}: Angriff in einem Min-Kapazitäts-Schnitt in {a}.{l_text}"
    return "info", line(label_unit, summary[0]) + " " + line(label_cap, summary[1])

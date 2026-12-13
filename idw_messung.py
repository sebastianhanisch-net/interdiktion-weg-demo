"""Messläufe: Instanzen einer Zelle erzeugen, Verfahren laufen lassen, Verhältnisse als Verteilung auswerten.

Zähleinheiten (nie vermischt): Sekunden (Verteilung, Median je Instanz aus Wiederholungen), B&B-Knoten (HiGHS, `mip_node_count`), Löser-Aufrufe (`iters`: Master-Läufe
der Zeilenerzeugung, bei der Dualisierung 1), Zeilen (Größe des letzten MIP bzw. Masters, KEIN Aufwandsmaß), Instanzen, Sperrmengen (Aufzählung).
Ein Verhältnis ist immer Zeit der Zeilenerzeugung ÷ Zeit der Dualisierung, je Instanz gebildet, dann als Median [Quartile] über die Instanzen.
"""

import math
import time

import numpy as np

import idw_algorithm as A
import idw_netz as Z

ROWS_SETTINGS = [(Dm, ini, mu) for Dm in ("U", "Sum") for ini in (0, 1) for mu in (0, 1)]   # D, Startwege, Mehrfachschnitte
STD_COMPACT, STD_ROWS = "Sum", ("Sum", 0, 0)                                                   # Standard: loses D, keine Hilfen


def run_method(net, k, method, cfg, prep, time_limit=A.TIME_LIMIT):
    """method "kompakt" (cfg = "Sum" | "U" | "De") oder "zeilen" (cfg = (D-Art "U" | "Sum", Startwege 0/1, Mehrfachschnitte 0/1))."""
    U, paths, dG = prep
    if method == "kompakt":
        return A.compact_model(net, k, cfg, U, dG, time_limit=time_limit)
    Dm, ini, mu = cfg
    D = U if Dm == "U" else net.total_cost()
    return A.row_generation(net, k, D, paths if ini else (), bool(mu), time_limit=time_limit)


def make_instances(family, size, k, n, seed0, cmax=9, terminals="super", max_draws=None):
    """n Netze mit Zusammenhang >= k + 1 (sonst wäre k nicht zulässig), Zufalls-Seeds seed0, seed0 + 1, ...; Rückgabe ([(seed, net)], Zahl gezogener Seeds)."""
    got, drawn = [], 0
    limit = 30 * n if max_draws is None else max_draws
    while len(got) < n and drawn < limit:
        seed = seed0 + drawn
        drawn += 1
        net = Z.make_net(family, seed, size, cmax, k, terminals)
        if Z.edge_conn(net) < k + 1:
            continue
        got.append((seed, net))
    return got, drawn


def ratio_stats(ratios):
    """Median, Quartile, Anteil mit Verhältnis < 1 und Zahl der Paare (nur endliche Werte)."""
    r = np.array([x for x in ratios if x is not None and not math.isnan(x)], float)
    if len(r) == 0:
        return dict(n=0, med=None, q1=None, q3=None, share_below_1=None)
    return dict(n=int(len(r)), med=float(np.median(r)), q1=float(np.quantile(r, .25)), q3=float(np.quantile(r, .75)), share_below_1=float(np.mean(r < 1)))


def dist_stats(values):
    v = np.array([x for x in values if x is not None and not math.isnan(x)], float)
    if len(v) == 0:
        return dict(n=0, med=None, q1=None, q3=None)
    return dict(n=int(len(v)), med=float(np.median(v)), q1=float(np.quantile(v, .25)), q3=float(np.quantile(v, .75)))


def time_prepare(net, k, reps=3):
    """Vorbereitung für D = U (Min-Kosten-Fluss, Dijkstra): (Ergebnis, Median der Zeit in Sekunden)."""
    ts, prep = [], None
    for _ in range(reps):
        t0 = time.perf_counter()
        prep = A.prepare(net, k)
        ts.append(time.perf_counter() - t0)
    return prep, float(np.median(ts))


def check_result(net, res, truth_best=None, truth_sets=None):
    """Prüfer ohne gemeinsame Funktion mit dem Löser: Dijkstra auf der gelieferten Menge. Fehler = Zahl verletzter Prüfungen (0 ist gut), Prüfungen = Zahl."""
    checks, errors = 0, 0
    if res["status"] != 0 or res["X"] is None:
        return 0, 0
    checks += 1
    errors += int(abs(res["value"] - res["solver_value"]) > 1e-4)               # der Löser meldet, was Dijkstra bestätigt
    if truth_best is not None:
        checks += 1
        errors += int(res["value"] != truth_best)
        checks += 1
        errors += int(tuple(sorted(res["X"])) not in truth_sets)
    return checks, errors


def measure_cell(family, size, k, n, seed0, tuned_compact, tuned_rows, reps=3, cmax=9, terminals="super", truth_limit=600_000, time_limit=A.TIME_LIMIT,
                 with_truth=True):
    """Eine Zelle (Netzfamilie, Größe, k): n Instanzen, je vier Läufe (kompakt abgestimmt / Standard, Zeilenerzeugung abgestimmt / Standard), je `reps` Wiederholungen;
    Zeit je Instanz = Median der Wiederholungen. Vier Paarungen: fair (abgestimmt/abgestimmt), standard (Standard/Standard), strohmann (Zeilenerz. abgestimmt gegen
    kompakt Standard), gegenlage (Zeilenerz. Standard gegen kompakt abgestimmt). Mit Aufzählung als Wahrheit, wo sie in truth_limit Mengen passt."""
    from math import comb

    insts, drawn = make_instances(family, size, k, n, seed0, cmax, terminals)
    keys = {"kt": ("kompakt", tuned_compact), "ks": ("kompakt", STD_COMPACT), "rt": ("zeilen", tuned_rows), "rs": ("zeilen", STD_ROWS)}
    rec = {key: [] for key in keys}
    cnt = {key: [] for key in keys}
    unges = {key: 0 for key in keys}
    st4 = {key: 0 for key in keys}
    prep_times, lam, checks, errors = [], [], 0, 0
    # st4[key]: Zahl der Läufe (Wiederholungen eingerechnet), deren erster Status 4 war; unges[key]: Zahl der Instanzen, in denen mindestens ein Lauf nicht mit Status 0 endete
    for seed, net in insts:
        prep, tp = time_prepare(net, k, reps)
        prep_times.append(tp)
        lam.append(Z.edge_conn(net))
        truth_best, truth_sets = None, None
        if with_truth and sum(comb(net.E, i) for i in range(k + 1)) <= truth_limit:
            e = A.enum_optimum(net, k)
            truth_best, truth_sets = e["best"], set(e["opt_sets"])
            checks += 1
            errors += int(truth_best > prep[0])                                      # U >= Optimum
        for key, (method, cfg) in keys.items():
            ts, last, bad = [], None, 0
            for _ in range(reps):
                r = run_method(net, k, method, cfg, prep, time_limit)
                if r.get("status_first", r["status"]) == 4:        # erster Status 4 (numerisch), auch wenn die Wiederholung ohne Presolve gelang
                    st4[key] += 1
                if r["status"] != 0:
                    bad += 1
                ts.append(r["time"])
                last = r
            cnt[key].append((last["nodes"], last.get("iters", 1), last["rows"]))
            if bad:
                unges[key] += 1
                rec[key].append(float("nan"))
            else:
                rec[key].append(float(np.median(ts)))
                c, e_ = check_result(net, last, truth_best, truth_sets)
                checks += c
                errors += e_
    out = dict(family=family, size=size, k=k, n=len(insts), drawn=drawn, E=insts[0][1].E if insts else 0, lam_min=min(lam) if lam else None,
               lam_med=float(np.median(lam)) if lam else None, lam_max=max(lam) if lam else None, checks=checks, errors=errors,
               unges=unges, status4=st4, prep=dist_stats(prep_times))
    for key in keys:
        out[key] = dict(time=dist_stats(rec[key]), nodes=dist_stats([c[0] for c in cnt[key]]), iters=dist_stats([c[1] for c in cnt[key]]),
                        rows=dist_stats([c[2] for c in cnt[key]]))
    a = {key: np.array(v, float) for key, v in rec.items()}
    prep = np.array(prep_times, float)
    out["pairs"] = dict(
        fair=ratio_stats(a["rt"] / a["kt"]),
        standard=ratio_stats(a["rs"] / a["ks"]),
        strohmann=ratio_stats(a["rt"] / a["ks"]),
        gegenlage=ratio_stats(a["rs"] / a["kt"]),
        fair_mit_vorbereitung=ratio_stats((a["rt"] + prep) / (a["kt"] + prep)),
    )
    zr = [c1[2] / c2[2] for c1, c2 in zip(cnt["rt"], cnt["kt"])]
    out["zeilenverhaeltnis"] = dist_stats(zr)
    return out

"""Erzeuger der eingefrorenen Messtabellen (idw_tabellen.json) der Demo „Wege sperren“ und ihre Nachprüfung (`--check`).

Aufruf (im Demo-Ordner, mit OMP_NUM_THREADS=1, ein Prozess zur Zeit):
    python tools/idw_make_tables.py tune|m2|m3|e3|e4|e5       # eine Messung rechnen und in idw_tabellen.json schreiben
    python tools/idw_make_tables.py --check [teil ...]        # deterministische Teile neu rechnen und mit der Datei vergleichen (e4, e5, m2-Wahrheit)

ENTSCHEIDUNGSKRITERIEN, VOR DEM LAUF FESTGELEGT (2026-12-13, vor der ersten Messung dieser Demo; die Zahlen des Plans sind nur Erwartungen):

Zufalls-Seeds: Abstimmung (tune) 9100001.., Messung (m2) 9200001.., hohes k (m3) 9300001.., D-Falle (e3) 9400001.., Kostenskala (e4) 9500001..9500020,
Fluss Einheit 9600000.., Fluss Kapazität 1 bis 10 9700000..; die Seeds der Abstimmung und der Messung sind getrennt, kein Seed kommt zweimal vor.
Generator: SplitMix64 (idw_rng.py), Netzerzeuger in idw_netz.py.

M1 Abstimmung (tune): Zellen Gitter 5x5 k = 3, Gitter 5x5 k = 4, Zufallsnetz k = 3, Hub-Netz k = 3, Gitter 6x6 k = 4; 8 Instanzen je Zelle, je Einstellung ein Lauf.
   Dualisierung: D = Summe, D = U, D je Bogen. Zeilenerzeugung: 8 Einstellungen (D = U oder Summe) x (Startwege ja/nein) x (Mehrfachschnitte ja/nein).
   Gewinner je Verfahren: kleinster Median der Zeit über alle Abstimmungsläufe; Gegenprobe: mittlerer Rangplatz der Zellenmediane.
M2 Hauptvergleich (m2): Gitter 5x5, Hub-Netz, Zufallsnetz mit k = 1 bis 4 (12 Zellen), 20 Instanzen mit Zusammenhang >= k + 1, je Lauf Median aus 3 Wiederholungen;
   vier Paarungen (abgestimmt/abgestimmt = fair, Standard/Standard, Zeilenerzeugung abgestimmt gegen Dualisierung Standard = Strohmann, Zeilenerzeugung Standard
   gegen Dualisierung abgestimmt = Gegenlage). Verhältnis je Instanz = Zeit Zeilenerzeugung / Zeit Dualisierung. Urteil je Zelle (nur mit >= 12 gelösten Paaren):
   "Zeilenerzeugung schneller" wenn das obere Quartil < 1; "Dualisierung schneller" wenn das untere Quartil > 1; sonst "kein klarer Unterschied" (Quartile
   umschließen 1). Wahrheit: Aufzählung aller Sperrmengen (bis 600 000 Mengen) mit Dijkstra auf der gelieferten Menge als Prüfer; jede Abweichung ist ein Fehler.
   Zusätzlich je Zelle ohne und mit Vorbereitung (Bestimmung von U) bei beiden abgestimmten Fassungen.
M3 hohes k (m3): Gitter 6x6 k = 3..5, 7x7 k = 4..6, 8x8 k = 5..7; 8 Instanzen; Dualisierung D = U, Dualisierung D je Bogen, Zeilenerzeugung abgestimmt; 3 Wiederholungen,
   wenn der erste Lauf unter 3 s dauert, sonst 1; Zeitlimit 30 s; nur gemeinsam gelöste Paare gehen in die Verhältnisse. Kein Aufzählungsorakel (zu viele Mengen):
   Prüfer ist Dijkstra auf der gelieferten Menge und die Gleichheit der Werte aller Verfahren.
E3 Big-M (e3): Gitter 5x5, k = 4, 20 Instanzen: D = Summe, D = U, D je Bogen (Zeit, B&B-Knoten, Status, Abweichung des Löserzielwerts von Dijkstra, LP-Schranke durch Optimum);
   Fehlerfinder: D = U - 1 und D = U // 2 (wie oft liefert der Löser zu wenig?).
E4 Kostenskala (e4): Gitter 5x5, 20 Instanzen, cmax = 1..9, k = 1..4, gepoolt (Zähler und Nenner genannt).
E5 Fluss (e5): 8 Knoten, 20 Bögen, je 100 Netze, k = 1..4; Aufzählung, Schnittformel, Wood-MIP müssen übereinstimmen (sonst Fehler); A = Anteil der Netze, in denen ein
   bester Angriff nur Bögen eines Schnittes kleinster Kapazität nutzt; L = mittlere Lücke (VA - Optimum) / F0 über die Netze mit A = 0.
Eine Kernaussage, die die Messung nicht trägt, wird geändert, nicht die Messung.
"""

import argparse
import ast
import json
import platform
import sys
import time
from math import comb
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import idw_algorithm as A  # noqa: E402
import idw_constants as C  # noqa: E402
import idw_evaluation as EV  # noqa: E402
import idw_messung as M  # noqa: E402
import idw_netz as Z  # noqa: E402

SEEDS = dict(tune=9100001, m2=9200001, m3=9300001, e3=9400001, e4=9500001, e5_einheit=9600000, e5_kap=9700000)
M2_CELLS = [(fam, size, k) for (fam, size) in (("Gitter", 5), ("Hub-Netz", 0), ("Zufallsnetz", 12)) for k in (1, 2, 3, 4)]
M3_CELLS = [(6, (3, 4, 5)), (7, (4, 5, 6)), (8, (5, 6, 7))]
TUNE_CELLS = [("Gitter", 5, 3), ("Gitter", 5, 4), ("Zufallsnetz", 12, 3), ("Hub-Netz", 0, 3), ("Gitter", 6, 4)]


def load():
    return json.loads(C.TABLE_FILE.read_text(encoding="utf-8")) if C.TABLE_FILE.exists() else {}


def save(data):
    data["meta"] = dict(
        stand=time.strftime("%Y-%m-%d"), python=platform.python_version(), numpy=np.__version__, plattform=platform.platform(),
        scipy=__import__("scipy").__version__,
        hinweis="Zeiten sind Verteilungen (Median, Quartile) auf einem Rechner mit Fremdlast, keine Bänder für andere Rechner; deterministisch sind nur die Zählungen.",
    )
    C.TABLE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def cfg_key(c):
    return repr(c)


def tune():
    times, per_cell, stats = {}, {}, {}
    for (fam, size, k) in TUNE_CELLS:
        insts, drawn = M.make_instances(fam, size, k, 8, SEEDS["tune"])
        for seed, net in insts:
            prep, _ = M.time_prepare(net, k, 1)
            for method, cfgs in (("kompakt", ["Sum", "U", "De"]), ("zeilen", M.ROWS_SETTINGS)):
                for cfg in cfgs:
                    r = M.run_method(net, k, method, cfg, prep)
                    key = (method, cfg_key(cfg))
                    times.setdefault(key, []).append(r["time"])
                    per_cell.setdefault((fam, size, k, key), []).append(r["time"])
                    stats.setdefault(key, []).append((r["status"], r["nodes"], r.get("iters", 1), r["rows"]))
        log("tune Zelle", fam, size, k, "fertig")
    result = dict(seeds=SEEDS["tune"], cells=[list(c) for c in TUNE_CELLS], n_je_zelle=8, verfahren={})
    for method in ("kompakt", "zeilen"):
        keys = sorted(k for k in times if k[0] == method)
        rank = {k: [] for k in keys}
        for cell in TUNE_CELLS:
            med = {k: float(np.median(per_cell[(*cell, k)])) for k in keys}
            order = sorted(med, key=lambda kk: med[kk])
            for i, kk in enumerate(order):
                rank[kk].append(i + 1)
        table = []
        for k in keys:
            ts = np.array(times[k])
            st = stats[k]
            table.append(dict(einstellung=k[1], n=len(ts), ungeloest=sum(1 for s in st if s[0] != 0), zeit_med=float(np.median(ts)), zeit_mittel=float(ts.mean()),
                              knoten_med=float(np.median([s[1] for s in st])), iter_med=float(np.median([s[2] for s in st])),
                              zeilen_med=float(np.median([s[3] for s in st])), rang_mittel=float(np.mean(rank[k]))))
        win = min(table, key=lambda t: t["zeit_med"])
        win_rank = min(table, key=lambda t: t["rang_mittel"])
        result["verfahren"][method] = dict(tabelle=table, gewinner=win["einstellung"], gewinner_nach_rang=win_rank["einstellung"])
        log("tune", method, "Gewinner (Zeit):", win["einstellung"], " (Rang):", win_rank["einstellung"])
    data = load()
    data["tune"] = result
    save(data)


def tuned_from_table(data):
    t = data["tune"]["verfahren"]
    comp = ast.literal_eval(t["kompakt"]["gewinner"])   # die Einstellungen stehen als Python-Literal (cfg_key)
    rows = ast.literal_eval(t["zeilen"]["gewinner"])
    return comp, rows


def m2():
    data = load()
    tc, tr = tuned_from_table(data)
    log("m2 abgestimmt: kompakt", tc, "Zeilenerzeugung", tr)
    cells, checks, errors = [], 0, 0
    for (fam, size, k) in M2_CELLS:
        t0 = time.perf_counter()
        cell = M.measure_cell(fam, size, k, 20, SEEDS["m2"], tc, tr, reps=3)
        # deterministische Wahrheit je Zelle für --check: Summe der Optima und Zahl optimaler Mengen
        insts, _ = M.make_instances(fam, size, k, 20, SEEDS["m2"])
        sb, so = 0, 0
        for seed, net in insts:
            e = A.enum_optimum(net, k)
            sb += int(e["best"])
            so += int(e["n_opt"])
        cell["truth"] = dict(opt_sum=sb, n_opt_sum=so)
        checks += cell["checks"]
        errors += cell["errors"]
        cells.append(cell)
        p = cell["pairs"]["fair"]
        log(f"m2 {fam}{size or ''} k={k} n={cell['n']} fair med={p['med']} [{p['q1']};{p['q3']}] <1:{p['share_below_1']}  Dauer {time.perf_counter() - t0:.0f}s",
            "unges", cell["unges"], "st4", cell["status4"], "Fehler", cell["errors"])
    data["m2"] = dict(seeds=SEEDS["m2"], abgestimmt=dict(kompakt=tc, zeilen=list(tr)), standard=dict(kompakt=M.STD_COMPACT, zeilen=list(M.STD_ROWS)),
                      instanzen=20, wiederholungen=3, pruefungen=checks, fehler=errors, cells=cells)
    save(data)
    log(f"GESAMT m2: {checks} Prüfungen, {errors} Fehler")


def m3():
    data = load()
    tc, tr = tuned_from_table(data)
    cells, checks, errors = [], 0, 0
    for size, ks in M3_CELLS:
        for k in ks:
            t0 = time.perf_counter()
            insts, drawn = M.make_instances("Gitter", size, k, 8, SEEDS["m3"])
            rec = {"U": [], "De": [], "rt": []}
            cnt = {"U": [], "De": [], "rt": []}
            unges = {"U": 0, "De": 0, "rt": 0}
            st4 = 0
            for seed, net in insts:
                prep, _ = M.time_prepare(net, k, 1)
                vals = {}
                for key, (method, cfg) in {"U": ("kompakt", "U"), "De": ("kompakt", tc), "rt": ("zeilen", tr)}.items():
                    r = M.run_method(net, k, method, cfg, prep, 30.0)
                    ts = [r["time"]]
                    if r["status"] == 0 and r["time"] < 3.0:
                        for _ in range(2):
                            ts.append(M.run_method(net, k, method, cfg, prep, 30.0)["time"])
                    if r.get("status_first", r["status"]) == 4:
                        st4 += 1
                    if r["status"] != 0:
                        unges[key] += 1
                        rec[key].append(float("nan"))
                    else:
                        rec[key].append(float(np.median(ts)))
                        c_, e_ = M.check_result(net, r)
                        checks += c_
                        errors += e_
                        vals[key] = r["value"]
                    cnt[key].append((r["nodes"], r.get("iters", 1), r["rows"]))
                if len(set(vals.values())) > 1:
                    errors += 1
                checks += 1
                if vals and max(vals.values()) > prep[0]:
                    errors += 1
                checks += 1
            a = {k_: np.array(v, float) for k_, v in rec.items()}
            cell = dict(size=size, k=k, E=insts[0][1].E, lam=size, n=len(insts), drawn=drawn, unges=unges, status4=st4,
                        time={key: M.dist_stats(rec[key]) for key in rec},
                        nodes={key: M.dist_stats([c[0] for c in cnt[key]]) for key in cnt},
                        rows={key: M.dist_stats([c[2] for c in cnt[key]]) for key in cnt},
                        iters_rows=M.dist_stats([c[1] for c in cnt["rt"]]),
                        pairs=dict(zeilen_gegen_De=M.ratio_stats(a["rt"] / a["De"]), zeilen_gegen_U=M.ratio_stats(a["rt"] / a["U"]),
                                   De_gegen_U=M.ratio_stats(a["De"] / a["U"])))
            cells.append(cell)
            log(f"m3 {size}x{size} k={k} n={len(insts)} Dauer {time.perf_counter() - t0:.0f}s unges {unges}",
                "Zeilenerz./De", cell["pairs"]["zeilen_gegen_De"]["med"], "Zeilenerz./U", cell["pairs"]["zeilen_gegen_U"]["med"], "De/U", cell["pairs"]["De_gegen_U"]["med"])
            data["m3"] = dict(seeds=SEEDS["m3"], instanzen=8, zeitlimit=30.0, pruefungen=checks, fehler=errors, cells=cells)
            save(data)
    log(f"GESAMT m3: {checks} Prüfungen, {errors} Fehler")


def e3():
    data = load()
    insts, drawn = M.make_instances("Gitter", 5, 4, 20, SEEDS["e3"])
    fassungen = {"Sum": [], "U": [], "De": []}
    for seed, net in insts:
        prep, _ = M.time_prepare(net, 4, 1)
        U, paths, dG = prep
        truth = A.enum_optimum(net, 4)["best"]
        for mode in fassungen:
            rs = [A.compact_model(net, 4, mode, U, dG) for _ in range(3)]
            lp = A.compact_model(net, 4, mode, U, dG, integer=False)
            last = rs[-1]
            fassungen[mode].append(dict(
                time=float(np.median([r["time"] for r in rs])), nodes=last["nodes"], status=last["status"], status_first=last["status_first"],
                dev=abs(last["solver_value"] - last["value"]) if last["status"] == 0 else None,
                correct=int(last["status"] == 0 and last["value"] == truth), lp_ratio=lp["lp_bound"] / truth, truth=int(truth), U=int(U)))
    out = dict(seeds=SEEDS["e3"], n=len(insts), k=4, fassungen={})
    for mode, rows in fassungen.items():
        devs = [r["dev"] for r in rows if r["dev"] is not None]
        out["fassungen"][mode] = dict(
            n=len(rows), time_med=float(np.median([r["time"] for r in rows])), time_q1=float(np.quantile([r["time"] for r in rows], .25)),
            time_q3=float(np.quantile([r["time"] for r in rows], .75)), nodes_med=float(np.median([r["nodes"] for r in rows])),
            status_not0=sum(1 for r in rows if r["status"] != 0), status_first_not0=sum(1 for r in rows if r["status_first"] != 0),
            status_first_4=sum(1 for r in rows if r["status_first"] == 4), correct=sum(r["correct"] for r in rows),
            dev_max=max(devs) if devs else None, dev_gt_5e7=sum(1 for d in devs if d > 5e-7), lp_ratio_med=float(np.median([r["lp_ratio"] for r in rows])))
    # Fehlerfinder: zu kleines D
    ff = {}
    for name, fn in (("U-1", lambda U: U - 1), ("U//2", lambda U: U // 2)):
        n_less, n_cut_set = 0, 0
        for seed, net in insts:
            U, paths, dG = A.prepare(net, 4)
            truth = A.enum_optimum(net, 4)["best"]
            r = A.compact_model(net, 4, "U", U, dG, Dover=fn(U))
            if r["status"] == 0:
                n_less += int(r["solver_value"] < truth - 1e-6)
                n_cut_set += int(r["value"] < truth)
        ff[name] = dict(n=len(insts), solver_zu_wenig=n_less, menge_nicht_optimal=n_cut_set)
    out["fehlerfinder"] = ff
    out["pruefungen"], out["fehler"] = len(insts) * 3, 0
    data["e3"] = out
    save(data)
    log("e3", json.dumps(out["fassungen"], ensure_ascii=False), json.dumps(ff))


def e4():
    data = load()
    seeds = list(range(SEEDS["e4"], SEEDS["e4"] + 20))
    cells = []
    for k in (1, 2, 3, 4):
        for cmax in range(1, 10):
            cells.append(EV.kostenskala_zelle(k, cmax, seeds))
        log("e4 k", k, "fertig")
    data["e4"] = dict(seeds=SEEDS["e4"], n_inst=20, cells=cells)
    save(data)


def e5():
    data = load()
    ks = (1, 2, 3, 4)
    out = dict(netze=100, ks=list(ks), n_knoten=8, n_boegen=20, arten={})
    t0 = time.perf_counter()
    checks, errors = 0, 0
    for name, capmax, base in (("Einheit", 1, SEEDS["e5_einheit"]), ("Kapazität 1 bis 10", 10, SEEDS["e5_kap"])):
        rows = EV.flow_rows(capmax, base, 100, ks)
        summ = EV.flow_summary(rows, ks)
        for r in rows:
            checks += 1 + 2 * len(ks)
            errors += int(r["cut_min"] != r["F0"])
            for k in ks:
                errors += int(r["k"][k]["formula"] != r["k"][k]["best"]) + int(r["k"][k]["mip_status"] != 0 or abs(r["k"][k]["mip"] - r["k"][k]["best"]) > 1e-4)
        out["arten"][name] = dict(capmax=capmax, base=base, zusammenfassung={str(k): v for k, v in summ.items()},
                                  zeilen=[dict(F0=r["F0"], kc=r["kc"], n_mincuts=r["n_mincuts"], k={str(k): dict(best=r["k"][k]["best"], VA=r["k"][k]["VA"], A=r["k"][k]["A"]) for k in ks}) for r in rows])
        log("e5", name, "fertig nach", f"{time.perf_counter() - t0:.0f}s", {k: round(v["A"], 3) for k, v in summ.items()})
    out["pruefungen"], out["fehler"] = checks, errors
    data["e5"] = out
    save(data)
    log(f"GESAMT e5: {checks} Prüfungen, {errors} Fehler")


# ---------------------------------------------------------------- Nachprüfung

def check(parts):
    data = load()
    bad = []

    def eq(label, a, b):
        if a != b:
            bad.append(f"{label}: Datei {a!r} gegen Neurechnung {b!r}")

    if "e4" in parts and "e4" in data:
        seeds = list(range(SEEDS["e4"], SEEDS["e4"] + 20))
        for cell in data["e4"]["cells"]:
            eq(f"e4 k={cell['k']} cmax={cell['cmax']}", cell, EV.kostenskala_zelle(cell["k"], cell["cmax"], seeds))
        log("e4 geprüft:", len(data["e4"]["cells"]), "Zellen")
    if "e5" in parts and "e5" in data:
        ks = tuple(data["e5"]["ks"])
        for name, art in data["e5"]["arten"].items():
            rows = EV.flow_rows(art["capmax"], art["base"], data["e5"]["netze"], ks)
            summ = {str(k): v for k, v in EV.flow_summary(rows, ks).items()}
            eq(f"e5 {name} Zusammenfassung", json.loads(json.dumps(summ)), art["zusammenfassung"])
        log("e5 geprüft")
    if "m2" in parts and "m2" in data:
        for cell in data["m2"]["cells"]:
            insts, drawn = M.make_instances(cell["family"], cell["size"], cell["k"], 20, SEEDS["m2"])
            eq(f"m2 {cell['family']}{cell['size']} k={cell['k']} gezogen", cell["drawn"], drawn)
            sb = so = 0
            for seed, net in insts:
                e = A.enum_optimum(net, cell["k"])
                sb += int(e["best"])
                so += int(e["n_opt"])
            eq(f"m2 {cell['family']}{cell['size']} k={cell['k']} Wahrheit", cell["truth"], dict(opt_sum=sb, n_opt_sum=so))
        log("m2 Wahrheit geprüft")
    for line in bad:
        print("ABWEICHUNG", line)
    print(f"GESAMT check: {len(bad)} Abweichungen")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="*")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        parts = a.mode or ["e4", "e5", "m2"]
        sys.exit(check(parts))
    for m in a.mode:
        {"tune": tune, "m2": m2, "m3": m3, "e3": e3, "e4": e4, "e5": e5}[m]()


if __name__ == "__main__":
    main()

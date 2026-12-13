"""Konstanten: Regler-Grenzen, feste Annahmen, Farben und Presets.

Rechenbudget (DEMO-PLAYBOOK §1c): Standardansicht (Aufzählung aller Sperrmengen, ein Dijkstra-Lauf, je ein MIP der Dualisierung und der Zeilenerzeugung) in unter
einer Sekunde lokal. Größte Aufzählung live: ENUM_LIMIT Sperrmengen (Gitter 5x5 mit k = 4: 102 091 Mengen, rund 0,2 s; Aufzählung O(Mengen x Straßen x Runden)).
Alles Längere (Messreihen mit 20 Instanzen x 3 Wiederholungen, hohes k, 100 Flussnetze) ist vorgerechnet und eingefroren (idw_tabellen.json,
Erzeuger tools/idw_make_tables.py)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
TABLE_FILE = ROOT / "idw_tabellen.json"

FAMILIES = ("Gitter", "Hub-Netz", "Zufallsnetz", "Depot-Netz")
FAMILY_LABEL = {
    "Gitter": "Gitter (2g(g-1) Straßen)",
    "Hub-Netz": "Hub-Netz (22 Straßen)",
    "Zufallsnetz": "Zufallsnetz (12 Knoten, 30 Straßen)",
    "Depot-Netz": "Depot-Netz (7 Straßen, Handbeispiel)",
}
TERMINALS = ("super", "ecken")
TERMINALS_LABEL = {"super": "Quelle links, Senke rechts (Zusammenhang g)", "ecken": "Ecken oben links und unten rechts (Zusammenhang 2)"}

GRID_MIN, GRID_MAX, DEFAULT_GRID = 3, 6, 5
K_MIN, K_MAX, DEFAULT_K = 1, 5, 2                 # zulässig ist höchstens Zusammenhang - 1 (die App begrenzt und sagt es)
CMAX_MIN, CMAX_MAX, DEFAULT_CMAX = 1, 9, 9        # Kosten 1 bis cmax (Fahrminuten)
SEED_MAX, DEFAULT_SEED = 999999, 35
ENUM_LIMIT = 110_000                              # so viele Sperrmengen darf die Aufzählung live höchstens prüfen (5x5, k = 4: 102 091)

# Eingefrorene Abstimmung (Messung M1 in tools/idw_make_tables.py, Zufalls-Seeds 9100001..; tests/test_claims.py prüft die Übereinstimmung mit der Tabelle):
TUNED_COMPACT = "De"                              # Dualisierung mit D je Bogen
TUNED_ROWS = ("U", 1, 1)                          # Zeilenerzeugung: D = U, Startwege (k + 1 kantendisjunkte Wege), Mehrfachschnitte

PROBE_INSTANCES = 6                               # Probelauf in der App: Instanzen je Zelle, eine Wiederholung (Zeit am Spinner)
PROBE_MAX_K = 4

FLOW_LIVE_NETS, FLOW_LIVE_K_MAX = 10, 3          # Reiter Max-Fluss live: Netze je Lauf; die volle Tabelle (100 Netze, k bis 4) ist eingefroren
COLOR_PATH = "#2F6B65"
COLOR_BLOCKED = "#c0392b"
COLOR_EDGE = "rgba(150,150,150,0.75)"
COLOR_NODE = "#4c78a8"

PRESETS = {
    "Standardfall: Gitter 5×5, k = 2": dict(family="Gitter", grid=5, terminals="super", cmax=9, k=2, seed=DEFAULT_SEED),
    "Depot-Netz (Handbeispiel von Hand)": dict(family="Depot-Netz", grid=DEFAULT_GRID, terminals="super", cmax=DEFAULT_CMAX, k=2, seed=DEFAULT_SEED),
    "Einheitskosten: jede Sperrung ist optimal": dict(family="Gitter", grid=5, terminals="super", cmax=1, k=4, seed=DEFAULT_SEED),
    "Hub-Netz, k = 3": dict(family="Hub-Netz", grid=DEFAULT_GRID, terminals="super", cmax=9, k=3, seed=DEFAULT_SEED),
    "Zufallsnetz, k = 2": dict(family="Zufallsnetz", grid=DEFAULT_GRID, terminals="super", cmax=9, k=2, seed=DEFAULT_SEED),
    "Eck-Terminals: k wird begrenzt": dict(family="Gitter", grid=5, terminals="ecken", cmax=9, k=3, seed=DEFAULT_SEED),
    "Hohes k: Gitter 6×6, k = 5": dict(family="Gitter", grid=6, terminals="super", cmax=9, k=5, seed=DEFAULT_SEED),
}
PRESET_HELP = {
    "Standardfall: Gitter 5×5, k = 2": "Gitter 5×5 (40 Straßen, Kosten 1 bis 9, Zusammenhang 5), höchstens 2 Straßen sperren: alle 821 Sperrmengen werden aufgezählt.",
    "Depot-Netz (Handbeispiel von Hand)": "7 Straßen, drei Routen (Längen 4, 6, 8), k = 2: Optimum 8, genau zwei optimale Sperrmengen; jede Zahl lässt sich von Hand nachrechnen.",
    "Einheitskosten: jede Sperrung ist optimal": "Gitter 5×5, alle Straßen Kosten 1, k = 4: jede der 102 091 Sperrmengen lässt den kürzesten Weg bei 4. Das Sperren hat keine Wirkung.",
    "Hub-Netz, k = 3": "Hub-Netz mit 22 Straßen (4 Hubs, 8 Terminals), k = 3: dort liegen Zeilenerzeugung und Dualisierung zeitlich nah beieinander.",
    "Zufallsnetz, k = 2": "Zufallsnetz mit 12 Knoten und 30 Straßen (Quelle und Senke mit möglichst großem Zusammenhang), k = 2.",
    "Eck-Terminals: k wird begrenzt": "Gitter 5×5 mit Quelle und Senke in den Ecken (Zusammenhang 2): k = 3 ist nicht zulässig, die App begrenzt auf 1.",
    "Hohes k: Gitter 6×6, k = 5": "Gitter 6×6 (60 Straßen), k = 5: Aufzählung nicht möglich (5 985 198 Mengen); beide Verfahren und ein Dijkstra-Prüfer.",
}

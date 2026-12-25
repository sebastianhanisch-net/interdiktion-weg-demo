# Wege sperren – Weg-Interdiktion exakt lösen – Streamlit-Demo

**[→ Demo live ausprobieren](https://sebastianhanisch-interdiktion-weg-demo.streamlit.app/)**

Stück 3 der Linie **Bilevel und Interdiktion** in der „Konzepte“-Reihe für die Website „Sebastian Hanisch – Operations Research und Machine Learning“. Es ist das Verfahrensstück: Der **Führer** (hier eine Störung) sperrt höchstens k Straßen eines Liefernetzes, der **Folger** (das Fahrzeug) fährt danach den kürzesten Weg von s nach t; der Führer will diesen Weg so lang wie möglich machen (max-min, Nullsumme). Die Demo löst das mit **zwei exakten Verfahren** und prüft beide gegen die Aufzählung aller Sperrmengen: der **Dualisierung** (ein einziges gemischt-ganzzahliges Programm, MIP) und der **Zeilenerzeugung** (Row Generation: ein Master wählt die Sperrung, Dijkstra liefert den kürzesten Weg, der als neue Nebenbedingung zurückkommt). Dazu kommt ein Reiter **Max-Fluss** (Experiment 5): dort sperrt der Angriff Bögen, um den größten Fluss zu senken.
Alle Netze, Fahrzeiten und Zufalls-Seeds sind **erfundene Daten**; das Anwendungsbeispiel (Lieferverkehr unter Straßensperrungen) dient der Anschauung und ist **keine Beratung**.

Nur beim Namen genannt (keine Verlinkung, keine Zahlen von dort): die Stücke 1 und 2 der Linie (Führer und Folger; `einebenen-umformung-demo` mit dem Big-M als eigenem Thema), `benders-demo` (kooperativ: Zerlegung gegen das direkte MIP, dort langsamer als das direkte MIP; hier ein anderes Problem: ein Dijkstra-Orakel statt eines LP-Teilproblems, und der Gegenspieler bestimmt die Zielfunktion), `menger-demo`, `edmonds-karp-demo`, `dijkstra-demo`, `robustheit-demo`.

## Warum dieses Problem

Wer wissen will, wie verwundbar ein Liefernetz ist, fragt: Welche k Straßen müssen ausfallen, damit der kürzeste Weg am längsten wird? Ist k Teil der Eingabe, dann ist die Entscheidungsfrage dazu (bringt das Sperren von k Straßen den kürzesten Weg auf mindestens h?) NP-vollständig, selbst wenn jede Straße die Länge 1 hat (Bar-Noy, Khuller, Schieber 1995, Satz 2.3). In NP liegt sie, weil sich eine Sperrmenge raten und mit Dijkstra prüfen lässt; als ein einziges MIP lässt sich das Problem durch Dualisierung schreiben (Israeli, Wood 2002). **Kernfrage:** Wann ist die Zeilenerzeugung schneller als die Dualisierung, wie stark hängt das Urteil an der Abstimmung (großes M, Startwege) und wie weit ist der Vergleich belastbar?

## Befunde und Korrekturen gegenüber dem Plan

Alle Zahlen sind mit einem anderen Generator und anderen Zufalls-Seeds neu gemessen. Wo sie vom Plan abweichen, gilt hier die Messung; die Botschaften sind entsprechend geändert.

| Plan sagte | Hier gemessen | Was geändert wurde |
|---|---|---|
| „kehrt sich im Hub-Netz bei k = 3 um (1,13 bis 1,22)“ | Hub-Netz, k = 3: Median 1,21 [0,47; 2,11], die Zeilenerzeugung ist in 45 % der Instanzen schneller. Die Quartile umschließen 1: **kein klarer Unterschied** (die Instanzen streuen von deutlich schneller bis deutlich langsamer), keine Umkehr. Auch k = 2 (0,96) und k = 4 (1,00) liegen so. | Verdikt kann „kein klarer Unterschied“ ausgeben (Quartile umschließen 1); keine Umkehr behauptet. |
| „Vorsprung 0,26 bis 0,82 in 5×5, Hub und Zufall mit k ≤ 4“ | In dieser Messung ist die Zeilenerzeugung in sechs von zwölf Zellen klar schneller (Median 0,16 bis 0,33), in sechs ist kein klarer Unterschied; in keiner Zelle ist die Dualisierung klar schneller. Die Zählung 6 gegen 6 hängt an Zellen nahe der Schwelle: bei der Wiederholung wechselte in zwei Zellen das Urteil (siehe Streuung zwischen Läufen). | Satz auf „klar schneller / kein klarer Unterschied“ je Zelle umgestellt (Tabelle unten). |
| „abgestimmte Zeilenerzeugung: D = U, ohne Startwege, mit Mehrfachschnitten“ | Die Abstimmung (5 Zellen × 8 Instanzen, andere Zufalls-Seeds) wählt **D = U, mit Startwegen, mit Mehrfachschnitten**: 0,013 s gegen 0,021 s ohne Startwege. Die Dualisierung wählt **D je Straße** (0,011 s gegen 0,033 s mit D = U). | Konstanten der App aus der Messung; Test prüft die Übereinstimmung mit der Tabelle. |
| „Status 4 in 3 von 240 Instanzen; Rückgabe 22,000001“ | Status 4 (numerisch) trat in 3 Läufen auf, alle in der abgestimmten Dualisierung auf dem Hub-Netz mit k = 3; die Wiederholung ohne Presolve löste alle drei. Sie löst nicht jeden Fall: in einer späteren Prüfung mit 600 weiteren Hub-Netz-Läufen (k = 3, D je Straße, andere Zufalls-Seeds) blieb zweimal auch die Wiederholung bei Status 4; die App zeigt dann „nicht bewiesen“ und keinen Wert (Zahl von einem unabhängigen Prüfer, nicht in den Tabellen). In Experiment 3 (drei Fassungen von D, je 20 Instanzen) weicht der Zielwert des Lösers bis zu 2,9·10⁻⁶ vom ganzzahligen Wert ab. „22,000001“ als Zahl ist hier nicht aufgezeichnet und wird nicht genannt. | Prüfer ist Dijkstra auf der gelieferten Menge, nicht der Zielwert des Lösers. |
| „loses D kostet das 8,6-Fache (Zeit), 125,5 gegen 1 Knoten“ | Gitter 5×5, k = 4, 20 Instanzen: D = Summe 0,292 s und 133 Knoten (Median), D = U 0,060 s und 58 Knoten, D je Straße 0,042 s und 1 Knoten. Das lose D kostet hier das 4,8-Fache der Zeit von D = U. | Zahlen des Plans (andere Instanzen) nicht übernommen. |
| „bester Max-Fluss-Angriff in einem Min-Kapazitäts-Schnitt in 76 bis 96 %; bei k = 4 in 57 % der Netze Optimum 0“ | Kapazität 1 bis 10: 96 / 87 / 80 / 76 % (k = 1 bis 4, 100 Netze); bei k = 4 ist das Optimum in 66 % der Netze 0. Einheitskapazität: 100 % (Beweis: jede Sperrung senkt den Fluss um höchstens 1, ein Min-Schnitt hat F0 Bögen, also ist das Optimum max(F0 − k, 0); steht als Docstring in `tests/test_oracle_interdiktion_weg.py`, nicht im Mathematik-Expander). | 57 % durch 66 % ersetzt. |
| „Zeilenerzeugung gewinnt in 33 von 33 Zellen; bei k = 10 von 12 Kanten scheitert die Dualisierung“ | **Nicht neu gemessen und nicht behauptet.** Gemessen ist: Gitter 6×6 bis 8×8 (60 bis 112 Straßen), k = 3 bis 7, 8 Instanzen, kein Lauf blieb ungelöst. Gitter 12×12 (264 Straßen) und k = 10 liegen außerhalb. | Messbereich in Tabelle und Text genannt. |
| „D je Bogen ist bei hohem k nicht besser als D = U“ | Der Median von D je Straße ÷ D = U liegt in 7 von 9 Zellen unter 1, aber in 8 von 9 Zellen umschließen die Quartile 1; in einer Zelle (7×7, k = 5) ist D = U klar schneller. | „kein klarer Vorteil“, nicht „nicht besser“. |
| „Verzögerung = Entfernen bei D ≥ U (bewiesen im Handbeispiel durch Aufzählung)“ | Der Satz folgt daraus, dass jeder Wert höchstens U ist (der Beweis steht noch nicht im Mathematik-Expander); durch Aufzählung am Handbeispiel (Depot-Netz) geprüft. | Wortlaut. |
| „E4 live auch mit 102 091 Mengen“ | Die Aufzählung läuft live bis 110 000 Sperrmengen (Gitter 5×5, k = 4: 102 091 Mengen, auf dem Entwicklungsrechner unter einer Sekunde; auf der Streamlit Community Cloud nicht gemessen). Die Tabellen über 20 Instanzen sind eingefroren. | Grenze `ENUM_LIMIT`. |

## Netzfamilien (Namen mit Maßzahl)

Zahlen anderer Demos der Linie dürfen nicht mit diesen verglichen werden, auch wenn der Name gleich ist: dort gibt es andere „Hub-Netze“ und „Zufallsnetze“.

| Familie | Aufbau | Straßen | Kosten | Zusammenhang s–t |
|---|---|---|---|---|
| Gitter g×g, Super-Terminals | Quelle links, Senke rechts über Zubringer (nicht sperrbar) | 2g(g−1) (5×5: 40; 8×8: 112) | 1 bis cmax (Standard 9) | g |
| Gitter g×g, Eck-Terminals | Quelle oben links, Senke unten rechts | 2g(g−1) | 1 bis cmax | 2 |
| Hub-Netz | 4 Hubs (6 Straßen, Kosten 1 bis 3), 8 Terminals mit je 2 Zufahrten (16 Straßen, Kosten 1 bis 9), Zubringer | 22 | 1 bis 9 | in den Messzellen 8 (bei anderen Zufalls-Seeds auch 7 oder 5) |
| Zufallsnetz | 12 Knoten, 30 Straßen, Quelle und Senke mit möglichst großem Zusammenhang | 30 | 1 bis 9 | in den Messzellen 2 bis 7 (Median 4 bis 5 je Zelle), bei anderen Zufalls-Seeds auch höher |
| Depot-Netz | von Hand: 7 Straßen, drei Routen der Längen 4, 6, 8 | 7 | 1 bis 4 | 3 |
| Max-Fluss (Experiment 5) | gerichtet, 8 Knoten, 20 Bögen, Quelle 0, Senke 7 | 20 Bögen | Kapazität 1 oder 1 bis 10 | – |

## Modell

Netz G = (V, E) mit ganzzahligen Fahrzeiten c_e, Quelle s, Senke t, Budget k. Der Führer wählt x ∈ {0,1}^E mit Σ x_e ≤ k (x_e = 1: Straße gesperrt, **Entfernen**), der Folger den kürzesten Weg im Rest. Es gibt nur einen Wert (Nullsumme): optimistisch und pessimistisch fallen zusammen, Gleichstände betreffen Sperrmenge und Weg, nicht den Wert. k darf höchstens Zusammenhang − 1 sein; die App begrenzt k und sagt es. Formeln: 📐-Expander der App.

## Methodik

* **Wahrheit:** Aufzählung aller Sperrmengen mit höchstens k Straßen (vektorisiertes Bellman-Ford über alle Mengen), live bis 110 000 Mengen. Unabhängige Orakel in den Tests: Bellman-Ford je Menge, Wegaufzählung (einfache Wege), Edmonds-Karp, Schnittaufzählung.
* **Dualisierung:** ein MIP mit Potenzialen π; D als große Konstante in drei Fassungen: Summe aller Kosten, U, und D je Straße (aus den kürzesten Abständen mit Schranken für π). U = Länge des längsten von k + 1 kantendisjunkten billigsten Wegen (Min-Kosten-Fluss als LP).
* **Zeilenerzeugung:** Master-MIP über die Sperrmenge mit einer Zeile je erzeugtem Weg, z ≤ L + (D − L) · x(P) mit L = min(Weglänge, D); Optionen: D (U oder Summe), Startwege (k + 1 kantendisjunkte), Mehrfachschnitte. Das Minimum ist nötig: Mit Mehrfachschnitten und D = U können Wege entstehen, die länger als D sind, und ohne das Minimum schneidet ihre Zeile zulässige Sperrungen ab (Gitter 4×4, Zufalls-Seed 133, k = 3, ohne Startwege: 18 statt 19 Minuten bei Status 0; Regressionstest).
* **Löser:** SciPy `milp` (HiGHS), immer `mip_rel_gap = 0`; „Status 0“ gilt nicht als Beweis: jeder Wert wird mit Dijkstra auf der gelieferten Sperrmenge nachgerechnet, ein zu kleines D (Fehlerfinder) fällt dabei zum Teil auf (Experiment 3). Status 4 wird einmal ohne Presolve wiederholt und gezählt.
* **Abstimmung vor dem Vergleich (M1):** je Verfahren die schnellste Einstellung auf eigenen Netzen (andere Zufalls-Seeds als die Messung); die Entscheidungskriterien stehen im Kopf von `tools/idw_make_tables.py`, vor dem Lauf festgelegt.
* **Messung (M2):** Gitter 5×5, Hub-Netz, Zufallsnetz, k = 1 bis 4, je 20 Instanzen, je Lauf der Median aus 3 Wiederholungen; Zeitverhältnis je Instanz = Zeit der Zeilenerzeugung ÷ Zeit der Dualisierung, dann Median [Quartile] über die Instanzen. Fünf Paarungen: **fair** (beide abgestimmt), fair mit der Bestimmung von U in beiden Zeiten, Standard gegen Standard (D = Summe, keine Hilfen), **Strohmann** (Zeilenerzeugung abgestimmt gegen Dualisierung mit losem D), **Gegenlage** (Zeilenerzeugung ohne Hilfen gegen Dualisierung abgestimmt). Urteil je Zelle nur mit mindestens 12 gelösten Paaren: Zeilenerzeugung klar schneller, wenn das obere Quartil unter 1 liegt; Dualisierung klar schneller, wenn das untere über 1 liegt; sonst kein klarer Unterschied.
* **Zähleinheiten (nie vermischt):** Sekunden (Verteilung), B&B-Knoten, Löser-Aufrufe (Master-Läufe), Zeilen (Modellgröße, kein Aufwandsmaß), Instanzen, Sperrmengen.
* **Eingefroren:** alle Messreihen mit mehr als 2 Sekunden Rechenzeit stehen in `idw_tabellen.json`, erzeugt von `tools/idw_make_tables.py`; `--check` rechnet die deterministischen Teile nach (Zählungen, Optima, Flüsse), Zeiten nie.

## Befunde (gemessen, keine Behauptungen)

Jede Zahl steht in `tests/test_claims.py` und wird dort aus der Tabelle oder durch Neurechnen bestimmt.

**Prüfungen:** Wert beider Verfahren gegen die Aufzählung (wo sie passt), Dijkstra auf der gelieferten Menge, U ≥ Optimum: 3 120 Prüfungen in M2, 360 in M3 (ohne Aufzählung, Gleichheit der Werte aller Verfahren und Dijkstra), 1 800 in Experiment 5 (davon 1 600 Vergleiche von Schnittformel und Wood-MIP mit der Aufzählung und 200 Prüfungen Max-Fluss = Min-Schnitt); **0 Fehler**.

**Experiment 2: Zeitverhältnis Zeilenerzeugung ÷ Dualisierung, faire Paarung, 20 Instanzen je Zelle** (unter 1: die Zeilenerzeugung ist schneller):

| Netz | k | Zeitverhältnis, Median [Quartile] | Zeilenerzeugung schneller in | Urteil |
|---|---|---|---|---|
| Gitter 5×5 | 1 | 0,21 [0,17; 0,34] | 90 % | Zeilenerzeugung schneller |
| Gitter 5×5 | 2 | 0,33 [0,25; 0,61] | 90 % | Zeilenerzeugung schneller |
| Gitter 5×5 | 3 | 0,47 [0,26; 1,10] | 65 % | kein klarer Unterschied |
| Gitter 5×5 | 4 | 0,28 [0,19; 0,48] | 95 % | Zeilenerzeugung schneller |
| Hub-Netz | 1 | 0,54 [0,33; 1,03] | 75 % | kein klarer Unterschied |
| Hub-Netz | 2 | 0,96 [0,22; 2,25] | 55 % | kein klarer Unterschied |
| Hub-Netz | 3 | 1,21 [0,47; 2,11] | 45 % | kein klarer Unterschied |
| Hub-Netz | 4 | 1,00 [0,65; 1,40] | 50 % | kein klarer Unterschied |
| Zufallsnetz | 1 | 0,16 [0,13; 0,22] | 95 % | Zeilenerzeugung schneller |
| Zufallsnetz | 2 | 0,26 [0,14; 0,76] | 75 % | Zeilenerzeugung schneller |
| Zufallsnetz | 3 | 0,33 [0,20; 0,71] | 75 % | Zeilenerzeugung schneller |
| Zufallsnetz | 4 | 0,53 [0,26; 1,56] | 70 % | kein klarer Unterschied |

* **Das Urteil hängt an der Paarung.** Zeilenerzeugung abgestimmt gegen Dualisierung mit losem D (Strohmann): Median 0,07 bis 0,29 in allen 12 Zellen. Standard gegen Standard: 0,18 bis 0,89. **Gegenlage** (Zeilenerzeugung ohne Hilfen gegen die abgestimmte Dualisierung): Median 1,50 bis 3,32 in allen neun Zellen mit k ≥ 2; die Dualisierung ist dort in fünf von neun Zellen klar schneller, in den übrigen vier kein klarer Unterschied (bei k = 1 nicht: im Gitter und im Zufallsnetz liegt der Median unter 1).
* **Bestimmung von U:** Median 1,3 bis 1,6 ms je Instanz (Min-Kosten-Fluss); mit ihr in beiden Zeiten ändert sich das Urteil in keiner der 12 Zellen (Medianverhältnisse 0,31 bis 1,18).
* **Streuung zwischen Läufen:** Die Messung wurde auf denselben Instanzen ein zweites Mal gerechnet (die Zählung des ersten Status 4 war im ersten Lauf unvollständig). Die Mediane der fairen Paarung wichen um bis zu 0,11 ab; in zwei von zwölf Zellen (Hub-Netz k = 1, Zufallsnetz k = 2) wechselte das Urteil zwischen „klar schneller“ und „kein klarer Unterschied“. Zellen nahe an 1 sind also Zeitmessungen auf einem belasteten Rechner, keine Konstanten.

**Experiment 6: großes k und größere Gitter (Gitter 6×6 bis 8×8, 8 Instanzen je Zelle, Zeitlimit 30 s, kein Lauf ungelöst):**

| Gitter | Straßen | k | Zeit D = U (s) | Zeit D je Straße (s) | Zeit Zeilenerzeugung (s) | Zeilenerz. ÷ D je Straße, Median [Quartile] | D je Straße ÷ D = U, Median [Quartile] |
|---|---|---|---|---|---|---|---|
| 6×6 | 60 | 3 | 0,13 | 0,07 | 0,02 | 0,18 [0,15; 0,32] | 0,75 [0,49; 1,26] |
| 6×6 | 60 | 4 | 0,18 | 0,15 | 0,03 | 0,23 [0,20; 0,73] | 0,66 [0,47; 1,10] |
| 6×6 | 60 | 5 | 0,24 | 0,20 | 0,09 | 0,37 [0,28; 0,74] | 0,93 [0,51; 1,41] |
| 7×7 | 84 | 4 | 0,29 | 0,21 | 0,02 | 0,17 [0,08; 0,56] | 0,89 [0,43; 1,05] |
| 7×7 | 84 | 5 | 0,51 | 0,90 | 0,06 | 0,07 [0,06; 0,09] | 1,62 [1,36; 1,87] |
| 7×7 | 84 | 6 | 0,35 | 0,48 | 0,12 | 0,26 [0,22; 0,46] | 0,94 [0,26; 1,67] |
| 8×8 | 112 | 5 | 0,73 | 0,59 | 0,05 | 0,08 [0,06; 0,13] | 0,89 [0,72; 1,24] |
| 8×8 | 112 | 6 | 1,21 | 1,28 | 0,14 | 0,13 [0,09; 0,14] | 1,21 [0,94; 1,49] |
| 8×8 | 112 | 7 | 2,25 | 1,72 | 0,22 | 0,27 [0,13; 0,46] | 0,87 [0,35; 1,18] |

In allen neun Zellen liegt auch das obere Quartil des Verhältnisses Zeilenerzeugung ÷ Dualisierung unter 1 (Mediane 0,07 bis 0,37). Das gilt für diese Gitter, **nicht** für das Hub-Netz (Experiment 2) und nicht als „überall“. D je Straße ist gegen D = U in 7 von 9 Zellen im Median schneller, in 8 von 9 umschließen die Quartile 1.

**Experiment 3: Wahl von D (Gitter 5×5, k = 4, 20 Instanzen, Median je Instanz aus 3 Läufen):**

| Fassung von D | Zeit, Median (s) | B&B-Knoten, Median | LP-Schranke ÷ Optimum, Median | Wert korrekt |
|---|---|---|---|---|
| Summe aller Kosten | 0,292 | 133 | 7,50 | 20 von 20 |
| D = U | 0,060 | 58 | 1,02 | 20 von 20 |
| D je Straße | 0,042 | 1 | 1,02 | 20 von 20 |

Die LP-Schranke von D je Straße ist im Median dieselbe wie die von D = U; die Knoten fallen trotzdem von 58 auf 1 (Erklärung nicht untersucht). Fehlerfinder: Mit D = U − 1 liefert der Löser in 10 von 20 Instanzen einen zu kleinen Zielwert (die gelieferte Menge war in 3 nicht optimal), mit D = U ÷ 2 in 20 von 20 (Menge in 20 nicht optimal): ein Prüfer, der nur den Zielwert liest, sähe nur den kleineren Wert. Dijkstra auf der gelieferten Sperrmenge deckt einen Teil davon auf (7 von 10 bei D = U − 1, 17 von 20 bei D = U ÷ 2: der Löserwert weicht dann vom Dijkstra-Wert ab); der Rest, 3 und 3 Fälle, zeigt sich erst im Vergleich mit der Aufzählung.

**Experiment 4: Optimale Sperrungen und Gleichstände (Gitter 5×5, 20 Instanzen, gepoolt):** Bei Einheitskosten (cmax = 1) ist jede Sperrmenge optimal (k = 2: 16 420 von 16 420). Bei cmax = 9 sind es 563 von 16 420 (k = 2), davon 77 % mit mehreren kürzesten Wegen; die Zahl der optimalen Mengen ist nicht monoton in cmax (k = 1: 133 bei cmax = 5, 209 bei cmax = 6). In keiner Zelle haben mehr als 5 von 20 Instanzen genau eine optimale Menge.

**Experiment 5: Max-Fluss (8 Knoten, 20 Bögen, 100 Netze je Kapazitätsart, k = 1 bis 4):** Schnittformel und Wood-MIP stimmen in allen 1 600 Vergleichen mit der Aufzählung überein (dazu 200 Prüfungen Max-Fluss = Min-Schnitt). Der beste Angriff liegt immer in *einem* Schnitt, aber nicht immer in einem Schnitt kleinster Kapazität: bei Kapazität 1 bis 10 in 96 / 87 / 80 / 76 % der Netze (k = 1 bis 4), bei Einheitskapazität in 100 %. In den Netzen, in denen er nicht in einem Min-Kapazitäts-Schnitt liegt (4 / 13 / 20 / 24 von 100), bleibt der Fluss des besten Angriffs innerhalb eines Min-Schnitts im Mittel um 6,5 / 7,1 / 10,2 / 9,0 % des Ausgangsflusses höher als beim Optimum. Bei k = 4 ist das Optimum in 66 % der Netze 0 (k reicht für einen Schnitt); in den 34 Netzen mit k kleiner als die kleinste Schnittgröße liegt der beste Angriff in 67,6 % (23 von 34) in einem Min-Kapazitäts-Schnitt.

**Die Presets (alle Zahlen aus der Aufzählung):** Standardfall Gitter 5×5, k = 2: 821 Sperrmengen, Optimum 15 Minuten (ohne Sperrung 8), 11 von 821 Mengen optimal, davon 5 mit mehreren kürzesten Wegen. Depot-Netz (von Hand nachrechenbar): 8 gegen 4 Minuten, 2 von 29 Mengen optimal. Einheitskosten, k = 4: alle 102 091 Mengen optimal, der Weg bleibt bei 4 Minuten. Hub-Netz k = 3: 6 gegen 3 Minuten, 2 von 1 794. Zufallsnetz k = 2: 9 gegen 7 Minuten, 4 von 466. Eck-Terminals: Zusammenhang 2, k wird auf 1 begrenzt, 26 gegen 21 Minuten, 6 von 41 (U = 30). Hohes k, 6×6, k = 5: 5 985 198 Mengen, keine Aufzählung, beide Verfahren liefern 26 (ohne Sperrung 18).

## Ehrliche Grenzen

* **Zeiten sind Verteilungen** auf einem Entwicklungsrechner mit Fremdlast (Python 3.14, SciPy 1.18, HiGHS über SciPy), keine Bänder für andere Rechner. Auf der Streamlit Community Cloud können die Zeiten abweichen (dort nicht gemessen). Kein Test prüft Sekunden.
* **Netzfamilien:** gemessen sind Gitter bis 8×8 (112 Straßen), das Hub-Netz (22) und das Zufallsnetz (12 Knoten, 30 Straßen). Aussagen über Straßennetze mit tausenden Kanten sind nicht belegt.
* **Instanzzahl:** 20 Instanzen je Zelle (M2) und 8 (M3); Zellen nahe an 1 sind unsicher (siehe Streuung zwischen Läufen).
* **Abstimmung:** „abgestimmt“ heißt die schnellste Einstellung auf eigenen Abstimmungsnetzen; auf anderen Netzen kann sie anders ausfallen. Die Gegenlage zeigt, wie stark das Urteil von der Wahl abhängt.
* **Zufallsnetz:** In der App hängt das Netz nicht von k ab (Wunsch-Zusammenhang 6); in den Messzellen wird es je k mit Wunsch-Zusammenhang k + 1 gezogen. Gleiche Zufalls-Seeds geben dort also nicht dieselben Netze.
* **Zeilen** der MIPs sind eine Modellgröße, kein Aufwandsmaß.
* **Literatur** (gelesen sind die genannten Stellen; die Demo behauptet keine Neuheit):
  * Israeli, Wood, *Shortest-Path Network Interdiction*, Networks 40 (2002), 97–111: das MIP der Dualisierung (dort mit einer Verzögerung je Bogen; große Werte bilden das Entfernen nach) und die Benders-Zerlegung mit einer Zeile je Weg. Die Zeilenerzeugung hier ist eine vereinfachte Fassung in Anlehnung daran (Koeffizient D − L statt der Verzögerung, ohne deren „supervalid inequalities“).
  * Bar-Noy, Khuller, Schieber, *The Complexity of Finding Most Vital Arcs and Nodes*, Bericht CS-TR-3539 der University of Maryland (1995), Satz 2.3: NP-Vollständigkeit auch bei Länge 1.
  * Khachiyan u. a., *On Short Paths Interdiction Problems*, DIMACS-Bericht 2007-02, Satz 2: den größtmöglichen Abstand nach k Sperrungen mit einem Faktor unter 2 anzunähern ist NP-schwer.
  * Wood, *Deterministic Network Interdiction*, Mathematical and Computer Modelling 17 (1993), 1–18 (S. 1, 4, 5 und 7): Fluss-Interdiktion ist NP-vollständig, auch wenn jeder Bogen eine Einheit Budget kostet. Das „Wood-MIP“ der Demo ist dessen Modell 4D für diesen Fall in knapper Schreibweise.

## Verifikation

- **Kern:** Handbeispiel Depot-Netz von Hand nachgerechnet (fünf einfache Wege der Längen 4, 6, 6, 6, 8; Optima 4, 6, 8 für k = 0, 1, 2; U = 6 und 8; LP-Schranken; Zeilenerzeugung Runde für Runde), Aufzählung, Zählung kürzester Wege, Fehlerfinder (zu kleines D, falsche Zählung), Status-Pfade per Monkeypatch (`tests/test_algorithm.py`).
- **Orakel:** `tests/test_oracle_interdiktion_weg.py`: vektorisierte Aufzählung gegen Bellman-Ford je Sperrmenge auf Gitter, Hub-Netz, Zufallsnetz, Eck-Terminals und Depot-Netz (bis k = Zusammenhang), beide Verfahren in allen Fassungen gegen die Aufzählung, Flüsse gegen Edmonds-Karp, Schnittaufzählung, Schnittformel und Wood-MIP; je ein eingebauter Fehler muss gefunden werden; Zweig-Test: keine Variante ist ein toter Zweig.
- **Randfälle, Verdikte, Presets:** `tests/test_edge_cases.py`, `tests/test_verdicts.py`, `tests/test_presets.py` (jedes Verdikt in jedem Zweig, jedes Preset zeigt, was sein Name sagt).
- **Zahlen:** `tests/test_claims.py` rechnet jede Zahl dieses README nach; `tests/test_tables.py` prüft Aufbau, Zählungen und Stichproben der eingefrorenen Tabellen (`python tools/idw_make_tables.py --check` rechnet alle deterministischen Teile nach).
- **Oberfläche:** AppTest (jeder Button, jeder Regler an den Grenzen, Eckfall-Matrix, Permalink, Reihenfolge der Abschnitte), Layout (Schnellstart oben in der Seitenleiste, fester Kopf, aktives Preset hervorgehoben), Footer, Laufzeit-Importe, Eigenständigkeit (`tests/test_copies.py`, Hash der kopierten Module).

**Tests:** 280 Tests (`pytest tests/`).

## Dateistruktur

| Datei | Zweck |
|---|---|
| `.github/workflows/tests.yml` | CI: Push, Pull Request, wöchentlicher Canary |
| `.gitignore` | venv, Caches, Streamlit-Secrets |
| `.streamlit/config.toml` | Streamlit-Einstellungen (keine Nutzungsstatistik) |
| `app.py` | Streamlit-App (Ergebnis, Kernfrage, Experimente 2 bis 6, Grenzen, Mathematik) |
| `idw_algorithm.py` | Kern: Aufzählung, Zählung kürzester Wege, kantendisjunkte Wege und U, Dualisierung, Zeilenerzeugung |
| `idw_constants.py` | Regler-Grenzen, Farben, Presets, abgestimmte Einstellungen |
| `idw_evaluation.py` | Analyse eines Szenarios, Probelauf, Auswertung der Tabellen, Verdikte als reine Funktionen |
| `idw_fluss.py` | Reiter Max-Fluss: Netze, Schnittformel, Wood-MIP, Aufzählung |
| `idw_layout.py` | Fester Kopf (Stylesheet) |
| `idw_messung.py` | Messläufe (Paarungen, Verteilungen, Prüfer) |
| `idw_netz.py` | Netzfamilien, Dijkstra, Kantenzusammenhang (kopierte Erzeuger, Hash im Test) |
| `idw_presets.py` | Permalink (Begrenzen), Presets (Schnellstart in der Seitenleiste), Zufalls-Seed-Button |
| `idw_rng.py` | SplitMix64 (unveränderte Kopie der Vorlage des Portfolios) |
| `idw_tabellen.json` | eingefrorene Messtabellen (M1 bis M3, E3 bis E5) |
| `idw_visualization.py` | Plotly-Abbildungen (Achsen gesperrt) |
| `modul_frisch.py` | lädt geänderte Hilfsmodule nach einem Update neu |
| `tools/idw_make_tables.py` | Erzeuger und Nachprüfung der Tabellen, Entscheidungskriterien im Kopf |
| `requirements-dev.txt` | Laufzeit plus pytest |
| `requirements.txt` | Laufzeit-Bibliotheken (ungepinnt) |
| `tests/` | Kern, Orakel, Randfälle, Verdikte, Presets, Zahlen, Tabellen, Layout, AppTest, Footer, Importe, Kopien |

## Bewusst nicht umgesetzt

* **PDF-Export:** nicht gebaut; die Ergebnisse stehen in der App.
* **Verzögern statt Entfernen** und unsichere Fahrzeiten: andere Stücke der Linie bzw. andere Demos.
* **Rucksack und andere ganzzahlige Folger** (dort reicht die Dualisierung nicht mehr; nicht gemessen) und **Härten gegen den besten Angriff:** andere Stücke der Linie.
* **Gitter über 8×8, echte Straßennetze, Benders-Zerlegung mit „supervalid inequalities“:** nicht gemessen.
* **Messung auf der Streamlit Community Cloud:** nicht gemacht; alle Zeiten stammen vom Entwicklungsrechner.

## Lokal ausführen

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

## Tests ausführen

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Gebaut mit Streamlit, Plotly, NumPy und SciPy (HiGHS).

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html).

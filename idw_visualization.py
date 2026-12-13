"""Plotly-Figuren (alle Achsen fest, fixedrange). Netze als Graph: Straßen grau mit Kosten am Rand, gesperrte Straßen rot gestrichelt, kürzester Weg nach der Sperrung grün."""

import plotly.graph_objects as go

import idw_constants as C

FONT = dict(size=12)


def _frame(fig, height=420, legend=True):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30, b=10), showlegend=legend, font=FONT,
                      legend=dict(orientation="h", yanchor="bottom", y=-0.12, x=0), plot_bgcolor="rgba(0,0,0,0)")
    return fig


def build_network(net, blocked=(), path=(), title=""):
    """Straßennetz. blocked: gesperrte Straßen (rot gestrichelt), path: Straßen des kürzesten Weges nach der Sperrung (grün, dick)."""
    blocked, path = set(blocked), set(path)
    fig = go.Figure()
    pos = net.pos

    def seg(e_list):
        xs, ys = [], []
        for e in e_list:
            u, v, _ = net.edges[e]
            xs += [pos[u][0], pos[v][0], None]
            ys += [pos[u][1], pos[v][1], None]
        return xs, ys

    plain = [e for e in range(net.E) if e not in blocked and e not in path]
    xs, ys = seg(plain)
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=C.COLOR_EDGE, width=1.5), hoverinfo="skip", name="Straße"))
    if path:
        xs, ys = seg(sorted(path - blocked))
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=C.COLOR_PATH, width=5), hoverinfo="skip", name="kürzester Weg nach der Sperrung"))
    if blocked:
        xs, ys = seg(sorted(blocked))
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=C.COLOR_BLOCKED, width=3, dash="dash"), hoverinfo="skip", name="gesperrt"))
    if net.sup:
        xs, ys = [], []
        for (a, b) in net.sup:
            xs += [pos[a][0], pos[b][0], None]
            ys += [pos[a][1], pos[b][1], None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color="rgba(150,150,150,0.35)", width=1, dash="dot"), hoverinfo="skip", name="Zubringer (nicht sperrbar)"))
    nodes = list(range(net.N))
    fig.add_trace(go.Scatter(
        x=[pos[v][0] for v in nodes], y=[pos[v][1] for v in nodes], mode="markers",
        marker=dict(size=[16 if v in (net.s, net.t) else 9 for v in nodes], color=[C.COLOR_PATH if v in (net.s, net.t) else C.COLOR_NODE for v in nodes]),
        hovertext=[("Quelle s" if v == net.s else "Senke t" if v == net.t else f"Knoten {v}") for v in nodes], hoverinfo="text", name="Knoten"))
    if net.E <= 70:
        for e, (u, v, c) in enumerate(net.edges):
            fig.add_annotation(x=(pos[u][0] + pos[v][0]) / 2, y=(pos[u][1] + pos[v][1]) / 2, text=str(c), showarrow=False, bgcolor="rgba(255,255,255,0.88)",
                               font=dict(size=10, color="#333"), borderpad=1)
    for v, label in ((net.s, "s"), (net.t, "t")):
        fig.add_annotation(x=pos[v][0], y=pos[v][1], text=f"<b>{label}</b>", showarrow=False, yshift=18, font=dict(size=13))
    fig.update_xaxes(visible=False, fixedrange=True)
    fig.update_yaxes(visible=False, fixedrange=True, scaleanchor="x", scaleratio=1)
    if title:
        fig.update_layout(title=dict(text=title, font=dict(size=14)))
    return _frame(fig, 430)


def build_hist(hist, base, best):
    """Wie viele Sperrmengen (Zähler) erreichen welchen Wert (Länge des kürzesten Weges in Minuten)? Der Wert ohne Sperrung und das Optimum sind markiert."""
    xs = sorted(hist)
    fig = go.Figure(go.Bar(x=xs, y=[hist[x] for x in xs], marker=dict(color=[C.COLOR_PATH if x == best else C.COLOR_NODE for x in xs]), name="Sperrmengen"))
    fig.add_vline(x=base, line=dict(color="#888", dash="dot"), annotation_text="ohne Sperrung", annotation_position="top")
    fig.update_xaxes(title="Länge des kürzesten Weges nach der Sperrung (Minuten)", fixedrange=True)
    fig.update_yaxes(title="Zahl der Sperrmengen", type="log", fixedrange=True)
    return _frame(fig, 300, legend=False)


def build_ratio_chart(cells, pairing, title=""):
    """Zeitverhältnis Zeilenerzeugung ÷ Dualisierung je Zelle: Median mit Quartilsbalken; Linie bei 1 (Gleichstand)."""
    xs, med, lo, hi = [], [], [], []
    for c in cells:
        p = c["pairs"][pairing]
        if p["med"] is None:
            continue
        xs.append(f"{c['label']} k={c['k']}")
        med.append(p["med"])
        lo.append(p["med"] - p["q1"])
        hi.append(p["q3"] - p["med"])
    fig = go.Figure(go.Scatter(x=xs, y=med, mode="markers", marker=dict(size=9, color=C.COLOR_NODE), error_y=dict(type="data", symmetric=False, array=hi, arrayminus=lo),
                               name="Median [Quartile]"))
    fig.add_hline(y=1, line=dict(color=C.COLOR_BLOCKED, dash="dash"), annotation_text="Gleichstand", annotation_position="top left")
    fig.update_yaxes(title="Zeit Zeilenerzeugung ÷ Zeit Dualisierung", type="log", fixedrange=True)
    fig.update_xaxes(fixedrange=True, tickangle=-35)
    if title:
        fig.update_layout(title=dict(text=title, font=dict(size=14)))
    return _frame(fig, 380, legend=False)


def build_cmax_chart(rows):
    """Kostenskala: Zahl optimaler Sperrmengen (Zähler) und Anteil mit mehreren kürzesten Wegen je cmax (gepoolt)."""
    xs = [r["cmax"] for r in rows]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=xs, y=[r["n_opt"] for r in rows], marker=dict(color=C.COLOR_NODE), name="optimale Sperrmengen", yaxis="y"))
    fig.add_trace(go.Scatter(x=xs, y=[100 * r["n_multi"] / r["n_opt"] if r["n_opt"] else 0 for r in rows], mode="lines+markers", line=dict(color=C.COLOR_BLOCKED),
                             name="Anteil mit mehreren kürzesten Wegen (%)", yaxis="y2"))
    fig.update_layout(yaxis=dict(title="optimale Sperrmengen", type="log", fixedrange=True), yaxis2=dict(title="Anteil (%)", overlaying="y", side="right", range=[0, 100], fixedrange=True))
    fig.update_xaxes(title="größte Straßenkosten cmax (Kosten 1 bis cmax)", dtick=1, fixedrange=True)
    return _frame(fig, 330)


def build_flow_chart(summaries):
    """Max-Fluss: Anteil der Netze, in denen ein bester Angriff in einem Schnitt kleinster Kapazität liegt, je k und Kapazitätsart."""
    fig = go.Figure()
    for name, sm in summaries.items():
        ks = sorted(sm)
        fig.add_trace(go.Scatter(x=ks, y=[100 * sm[k]["A"] for k in ks], mode="lines+markers", name=name))
    fig.update_xaxes(title="Budget k (Bögen)", dtick=1, fixedrange=True)
    fig.update_yaxes(title="A: bester Angriff in einem Min-Kapazitäts-Schnitt (%)", range=[0, 105], fixedrange=True)
    return _frame(fig, 320)

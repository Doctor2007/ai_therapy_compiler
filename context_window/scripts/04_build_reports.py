#!/usr/bin/env python3
"""
Step 4: build ONE short report per client. This is the end product.

Each report is a single HTML file that opens in any browser (no internet, no code needed):
  * client number and source video
  * a few stats
  * what the client is dealing with (the themes, one colour each)
  * a graph of the facts: one box per fact, coloured by theme, arrows for the links the client described

Reads   out/facts.csv, themes.csv, edges.csv, drops.csv (optional), speaker_overrides.csv (optional)
        data/working/t*.txt    original trimmed transcripts (quotes are re-checked here)
        ../held_out/meta.csv   optional: video title / link / topic (header only)
Writes  ../reports/client_<ID>.html

Run it yourself at the end, from context_window/:
    python scripts/04_build_reports.py
"""
import argparse
import html
import io
import re
import textwrap
from pathlib import Path

import pandas as pd

LINE = re.compile(r"^\[(\d+)\]\s+([TC]):\s(.*)$")
LABEL = {"client_stated_cause": "led to", "followed_by": "then", "conflicts_with": "conflicts with",
         "co_occurs_with": "goes together with", "supports": "supports", "relates_to": ""}
SYMMETRIC = {"conflicts_with", "co_occurs_with", "relates_to"}   # these have no direction
COLOURS = [("#dbe8fb", "#4f7cb8"), ("#fde6cf", "#cf7a2e"), ("#dcf0dc", "#4f9a52"), ("#eadff5", "#8a62b8"),
           ("#fff3c4", "#b8962e"), ("#fbdde6", "#c4577b"), ("#d6f0ef", "#3f9a97"), ("#e6e6e6", "#7d7d7d")]
ESC = lambda s: html.escape(str(s))
norm = lambda s: " ".join(str(s).split())


def ids(cell):
    return [x.strip() for x in str(cell).replace(",", ";").split(";") if x.strip()]


def read(out, name, required=True):
    p = out / name
    if not p.exists():
        if required:
            raise SystemExit(f"Cannot find {p}")
        return None
    return pd.read_csv(p, dtype=str, keep_default_na=False)


# --------------------------------------------------------------------------- graph
def draw_graph(nodes, edges):
    """nodes: list of dicts(id,label,colour,ok); edges: list of (src, relation, dst). Returns an inline SVG string.
    Layout: top to bottom (causes above effects), rows wrapped to page width. Only matplotlib + networkx."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import networkx as nx
    from matplotlib.font_manager import FontProperties
    from matplotlib.patches import FancyBboxPatch
    from matplotlib.textpath import TextToPath

    plt.rcParams["font.family"] = "DejaVu Sans"
    plt.rcParams["svg.fonttype"] = "none"
    FS, LH, PAD_X, PAD_Y, WRAP = 11.5, 0.22, 0.5, 0.38, 24
    GAP_X, GAP_L, GAP_SUB, GAP_C, MAXW, M = 0.5, 1.15, 0.55, 0.8, 10.5, 0.35
    fp, ttp = FontProperties(family="DejaVu Sans", size=FS), TextToPath()
    tw = lambda t: ttp.get_text_width_height_descent(t, fp, False)[0] / 72

    if not nodes:
        return ""
    info = {n["id"]: n for n in nodes}
    G = nx.DiGraph()
    G.add_nodes_from(info)
    for s, _, t in edges:
        if s != t and s in G and t in G:
            G.add_edge(s, t)
    U = G.to_undirected()
    lines = {n: textwrap.wrap(info[n]["label"], WRAP) or [""] for n in G}
    size = {n: (max(tw(l) for l in lines[n]) + PAD_X, len(lines[n]) * LH + PAD_Y) for n in G}
    order_in = {n: i for i, n in enumerate(info)}

    # ---- layout every connected group (relative coordinates)
    groups = []
    for comp in sorted((c for c in nx.weakly_connected_components(G) if len(c) > 1), key=len, reverse=True):
        H = nx.DiGraph(G.subgraph(comp))
        while True:                                   # break loops so that layers exist
            try:
                H.remove_edge(*nx.find_cycle(H)[-1][:2])
            except nx.NetworkXNoCycle:
                break
        layer = {}
        for n in nx.topological_sort(H):
            layer[n] = max([layer[p] + 1 for p in H.predecessors(n)], default=0)
        L = {}
        for n in sorted(comp, key=order_in.get):
            L.setdefault(layer[n], []).append(n)
        for _ in range(6):                            # order boxes inside each layer to reduce crossings
            npos = {n: (i + 0.5) / len(col) for col in L.values() for i, n in enumerate(col)}
            for l in sorted(L):
                L[l].sort(key=lambda n: sum(npos[m] for m in U[n]) / max(1, len(U[n])))
        rows = []                                     # wrap wide layers into several visual rows
        for l in sorted(L):
            chunks, cur, curw = [], [], 0.0
            for n in L[l]:
                w = size[n][0]
                if cur and curw + GAP_X + w > MAXW:
                    chunks.append(cur)
                    cur, curw = [n], w
                else:
                    curw += (GAP_X if cur else 0) + w
                    cur.append(n)
            chunks.append(cur)
            for i, ch in enumerate(chunks):
                rows.append((ch, GAP_L if i == len(chunks) - 1 else GAP_SUB))
        rw = [sum(size[n][0] for n in ch) + GAP_X * (len(ch) - 1) for ch, _ in rows]
        cw, rel, y = max(rw), {}, 0.0
        for (ch, gap), w in zip(rows, rw):
            rh = max(size[n][1] for n in ch)
            x = (cw - w) / 2
            for n in ch:
                rel[n] = (x + size[n][0] / 2, y + rh / 2)
                x += size[n][0] + GAP_X
            y += rh + gap
        groups.append((rel, cw, y - rows[-1][1]))

    pos, x, y, rowh, total_w = {}, 0.0, 0.0, 0.0, 0.0     # pack the groups onto the page
    for rel, cw, ch in groups:
        if x > 0 and x + cw > MAXW:
            y += rowh + GAP_C
            x, rowh = 0.0, 0.0
        for n, (rx, ry) in rel.items():
            pos[n] = (M + x + rx, M + y + ry)
        x += cw + GAP_C
        rowh = max(rowh, ch)
        total_w = max(total_w, x - GAP_C)
    y += rowh

    iso = [n for n in info if G.degree(n) == 0]
    iso_title = None
    if iso:
        y += GAP_C if groups else 0
        iso_title = M + y + 0.15
        y += 0.55
        x, rowh = 0.0, 0.0
        for n in iso:
            w, h = size[n]
            if x > 0 and x + w > MAXW:
                y += rowh + 0.3
                x, rowh = 0.0, 0.0
            pos[n] = (M + x + w / 2, M + y + h / 2)
            x += w + 0.35
            rowh = max(rowh, h)
            total_w = max(total_w, x - 0.35)
        y += rowh

    W, Hh = total_w + 2 * M, y + 2 * M
    fig = plt.figure(figsize=(W, Hh), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(Hh, 0)
    ax.axis("off")

    # ---- merge two-way links into one double-headed arrow
    drawn = {}
    for s, rel, t in edges:
        if s == t or s not in pos or t not in pos:
            continue
        if rel in SYMMETRIC:
            drawn.setdefault((frozenset((s, t)), rel), dict(s=s, t=t, rel=rel, both=True))
        elif (t, s, rel) in drawn:
            drawn[(t, s, rel)]["both"] = True
        else:
            drawn.setdefault((s, t, rel), dict(s=s, t=t, rel=rel, both=False))
    opposite = {(d["s"], d["t"]) for d in drawn.values()}

    rects = {n: (pos[n][0] - size[n][0] / 2, pos[n][1] - size[n][1] / 2,
                 pos[n][0] + size[n][0] / 2, pos[n][1] + size[n][1] / 2) for n in pos}
    fps = FontProperties(family="DejaVu Sans", size=9.5)

    def bez(p0, p1, rad, t):                           # same curve matplotlib draws for arc3
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        cx, cy = mx - rad * dy, my + rad * dx
        return ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * cx + t * t * p1[0],
                (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * cy + t * t * p1[1])

    def inside(x, y, r, pad=0.06):
        return r[0] - pad <= x <= r[2] + pad and r[1] - pad <= y <= r[3] + pad

    def hits(p0, p1, rad, skip):
        n = 0
        for k in range(1, 24):
            x, y = bez(p0, p1, rad, k / 24)
            if any(inside(x, y, r) for m, r in rects.items() if m not in skip):
                n += 1
        return n

    placed = []                                        # label boxes already used
    for d in drawn.values():
        s, t, rel = d["s"], d["t"], d["rel"]
        (xa, ya), (xb, yb) = pos[s], pos[t]
        (wa, ha), (wb, hb) = size[s], size[t]
        if yb > ya + 0.05:
            p0, p1, r0 = (xa, ya + ha / 2), (xb, yb - hb / 2), 0.0
        elif yb < ya - 0.05:                           # arrow pointing back up (a loop)
            p0, p1, r0 = (xa, ya - ha / 2), (xb, yb + hb / 2), 0.3
        elif xb >= xa:
            p0, p1, r0 = (xa + wa / 2, ya), (xb - wb / 2, yb), 0.25
        else:
            p0, p1, r0 = (xa - wa / 2, ya), (xb + wb / 2, yb), 0.25
        if (t, s) in opposite and not d["both"]:       # two different links in opposite directions
            r0 += 0.18
        best, best_hits = r0, None                     # bend the arrow if a box is in the way
        for rad in (r0, r0 + 0.25, r0 - 0.25, r0 + 0.45, r0 - 0.45, r0 + 0.7, r0 - 0.7):
            n = hits(p0, p1, rad, {s, t})
            if best_hits is None or n < best_hits:
                best, best_hits = rad, n
            if n == 0:
                break
        rad = best
        style = "-" if rel == "relates_to" else ("<|-|>" if d["both"] else "-|>")
        ax.annotate("", xy=p1, xytext=p0, zorder=1,
                    arrowprops=dict(arrowstyle=style, color="#5a6b7b", lw=1.5, shrinkA=0, shrinkB=0,
                                    mutation_scale=16, connectionstyle=f"arc3,rad={rad}"))
        text = LABEL.get(rel, rel.replace("_", " "))
        if text:
            lw_, lh_ = ttp.get_text_width_height_descent(text, fps, False)[0] / 72 + 0.34, 0.32
            spot = None
            for tt in (0.5, 0.36, 0.64, 0.26, 0.74, 0.16, 0.84):
                x, y = bez(p0, p1, rad, tt)
                box = (x - lw_ / 2, y - lh_ / 2, x + lw_ / 2, y + lh_ / 2)
                free = not any(box[0] < r[2] and box[2] > r[0] and box[1] < r[3] and box[3] > r[1]
                               for r in list(rects.values()) + placed)
                if free:
                    spot = (x, y, box)
                    break
            if spot is None:
                x, y = bez(p0, p1, rad, 0.5)
                spot = (x, y, (x - lw_ / 2, y - lh_ / 2, x + lw_ / 2, y + lh_ / 2))
            placed.append(spot[2])
            ax.text(spot[0], spot[1], text, ha="center", va="center", fontsize=9.5, color="#3d4a57",
                    zorder=4, bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#cfd8e3", lw=0.7))
    for n, (cx, cy) in pos.items():
        w, h = size[n]
        fill, edge = COLOURS[info[n]["colour"] % len(COLOURS)]
        bad = not info[n]["ok"]
        ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.12",
                                    fc=fill, ec="#c0392b" if bad else edge, lw=2.2 if bad else 1.5,
                                    ls="--" if bad else "-", zorder=3))
        ax.text(cx, cy, "\n".join(lines[n]), ha="center", va="center", fontsize=FS, color="#1d2733",
                zorder=5, linespacing=1.25)
    if iso_title is not None:
        ax.text(M, iso_title, "Not linked to anything else", fontsize=11, color="#5b6773", style="italic", va="center")

    buf = io.BytesIO()
    fig.savefig(buf, format="svg")
    plt.close(fig)
    svg = buf.getvalue().decode("utf-8")
    svg = svg[svg.index("<svg"):]
    return re.sub(r'width="[\d.]+pt" height="[\d.]+pt"',
                  f'style="width:100%;max-width:{int(W * 96)}px;height:auto"', svg, count=1)


# --------------------------------------------------------------------------- report
CSS = """
body{font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:#1d2733;background:#fff;
max-width:1040px;margin:2rem auto;padding:0 1.2rem}
h1{font-size:1.8rem;margin:.1rem 0 .2rem}
h2{font-size:1.2rem;margin:2rem 0 .7rem;padding-bottom:.3rem;border-bottom:1px solid #d8dee6}
.sub{color:#5b6773;margin:0}
.stats{margin:1.1rem 0}
.stat{display:inline-block;background:#f3f6fa;border-radius:8px;padding:.45rem .9rem;margin:0 .5rem .5rem 0;min-width:7rem}
.stat b{display:block;font-size:1.25rem}
.stat span{color:#5b6773;font-size:.82rem}
ul.themes{list-style:none;padding:0}
ul.themes li{margin:.45rem 0}
.sw{display:inline-block;width:1rem;height:1rem;border-radius:4px;border:2px solid;vertical-align:-.15rem;margin-right:.5rem}
.small{font-size:.85rem;color:#5b6773}
.graph{border:1px solid #d8dee6;border-radius:8px;padding:.6rem;overflow-x:auto}
@media print{body{margin:0;max-width:none}}
"""


def build_one(tid, F, T, E, turns, overrides, n_drops, meta):
    t_int = int(tid)
    F = F[F["transcript_id"] == tid]
    T = T[T["transcript_id"] == tid]
    fids = set(F["fact_id"])
    E = E[E["source"].isin(fids) & E["target"].isin(fids)]

    def spk(u):
        t = turns.get((t_int, u))
        return None if t is None else overrides.get((t_int, u), t[0])

    n_turns = sum(1 for (a, _) in turns if a == t_int)
    n_client = sum(1 for (a, u) in turns if a == t_int and spk(u) == "C")

    def quote_ok(turn_ids, quote):
        cited = [turns[(t_int, int(u))][1] for u in ids(turn_ids) if u.isdigit() and (t_int, int(u)) in turns and spk(int(u)) == "C"]
        parts = [norm(p) for p in str(quote).split("||") if norm(p)]
        return bool(parts) and all(any(p in c for c in cited) for p in parts)

    ok = {r.fact_id: quote_ok(r.turn_ids, r.quote) for r in F.itertuples()}
    n_q = len(ok) + len(E)
    n_q_ok = sum(ok.values()) + sum(quote_ok(r.turn_ids, r.quote) for r in E.itertuples())

    counts = F["theme"].value_counts()
    themes = []                                        # biggest theme first; its position decides the colour
    for name, n in counts.items():
        if not str(name).strip():
            continue
        d = T.loc[T["theme_name"] == name, "definition"]
        themes.append((name, d.iloc[0] if len(d) else "", int(n)))
    cidx = {name: i for i, (name, _, _) in enumerate(themes)}

    nodes = [dict(id=r.fact_id, label=r.fact, colour=cidx.get(r.theme, 0), ok=ok[r.fact_id]) for r in F.itertuples()]
    svg = draw_graph(nodes, [(r.source, r.relation, r.target) for r in E.itertuples()])

    sub = []
    if meta:
        if meta.get("video_title"):
            sub.append(f"Source video: {ESC(meta['video_title'])}")
        if meta.get("topic"):
            sub.append(f"Conversation topic: {ESC(meta['topic'])}")
    link = f" · <a href='{ESC(meta['video_url'])}'>video</a>" if meta and meta.get("video_url") else ""
    stats = [(n_turns, "turns in transcript"), (n_client, "client turns"), (n_drops, "turns removed as procedural"),
             (len(F), "facts in graph"), (len(themes), "themes"), (len(E), "links"),
             (f"{n_q_ok} / {n_q}", "quotes found word for word")]
    stat_html = "".join(f"<div class='stat'><b>{a}</b><span>{b}</span></div>" for a, b in stats)
    th_html = "".join(
        f"<li><span class='sw' style='background:{COLOURS[i % len(COLOURS)][0]};border-color:{COLOURS[i % len(COLOURS)][1]}'></span>"
        f"<b>{ESC(n)}</b> — {ESC(d)} <span class='small'>({c})</span></li>"
        for i, (n, d, c) in enumerate(themes)) or "<li>No themes found.</li>"

    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Client {tid}</title><style>{CSS}</style></head><body>
<h1>Client {tid}</h1>
<p class="sub">{' · '.join(sub)}{link}</p>
<div class="stats">{stat_html}</div>
<h2>What this client is dealing with</h2>
<ul class="themes">{th_html}</ul>
<h2>Graph</h2>
<div class="graph">{svg or '<p>No graph data.</p>'}</div>
</body></html>"""
    return page, dict(facts=len(F), themes=len(themes), links=len(E), quotes=f"{n_q_ok}/{n_q}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--working", default="data/working")
    ap.add_argument("--reports", default="../reports", help="where the finished reports go (outside the agent's folder)")
    ap.add_argument("--meta", default="../held_out/meta.csv", help="optional: video title / link / topic")
    args = ap.parse_args()
    out = Path(args.out)

    F, T, E = read(out, "facts.csv"), read(out, "themes.csv"), read(out, "edges.csv")
    D, O = read(out, "drops.csv", False), read(out, "speaker_overrides.csv", False)

    turns = {}
    for f in sorted(Path(args.working).glob("t*.txt")):
        tid = int(f.stem[1:])
        for line in f.read_text(encoding="utf-8").splitlines():
            m = LINE.match(line)
            if m:
                turns[(tid, int(m.group(1)))] = (m.group(2), norm(m.group(3)))
    if not turns:
        raise SystemExit(f"No transcripts in {args.working}/")
    overrides = {(int(r.transcript_id), int(r.utterance_id)): r.corrected_speaker for r in O.itertuples()} if O is not None and len(O) else {}
    meta = pd.read_csv(args.meta, dtype=str, keep_default_na=False).set_index("transcript_id") if Path(args.meta).exists() else None

    rep = Path(args.reports)
    rep.mkdir(parents=True, exist_ok=True)
    for tid in sorted(set(F["transcript_id"]), key=int):
        n_drops = int((D["transcript_id"] == tid).sum()) if D is not None else 0
        m = meta.loc[tid].to_dict() if meta is not None and tid in meta.index else None
        page, st = build_one(tid, F, T, E, turns, overrides, n_drops, m)
        (rep / f"client_{tid}.html").write_text(page, encoding="utf-8")
        print(f"client {tid}: {st['facts']} facts, {st['themes']} themes, {st['links']} links, "
              f"quotes {st['quotes']}  ->  {rep / f'client_{tid}.html'}")


if __name__ == "__main__":
    main()

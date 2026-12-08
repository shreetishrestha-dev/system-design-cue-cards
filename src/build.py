"""Render system-design cue cards (HTML + SVG) to a PDF with headless Chrome."""
import html, math, os, re, shutil, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOCS = os.path.join(ROOT, "docs")
sys.path.insert(0, HERE)
from data1 import SYSTEMS as S1
from data2 import SYSTEMS as S2
from data3 import SYSTEMS as S3

SYSTEMS = S1 + S2 + S3

KIND = {  # fill, stroke, text
    "client": ("#EEF2F7", "#64748B", "#1E293B"),
    "edge":   ("#E0F2FE", "#0284C7", "#0C4A6E"),
    "svc":    ("#EDE9FE", "#7C3AED", "#3B0764"),
    "db":     ("#DCFCE7", "#16A34A", "#14532D"),
    "cache":  ("#FEF3C7", "#D97706", "#78350F"),
    "queue":  ("#FCE7F3", "#DB2777", "#831843"),
    "ext":    ("#F1F5F9", "#94A3B8", "#334155"),
}
CW, RH, BW, BH = 150, 74, 124, 40  # col width, row height, box w, box h
PAD = 14


def esc(s):
    return html.escape(s, quote=True)


def box_center(n):
    c, r = n[0], n[1]
    return PAD + c * CW + BW / 2, PAD + r * RH + BH / 2


def clip(cx, cy, tx, ty, w=BW, h=BH):
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    sx = (w / 2 + 3) / abs(dx) if dx else 1e9
    sy = (h / 2 + 3) / abs(dy) if dy else 1e9
    s = min(sx, sy)
    return cx + dx * s, cy + dy * s


def svg(sysd):
    nodes, edges = sysd["nodes"], sysd["edges"]
    maxc = max(n[0] for n in nodes.values())
    maxr = max(n[1] for n in nodes.values())
    W = PAD * 2 + maxc * CW + BW
    H = PAD * 2 + maxr * RH + BH
    out = [f'<svg viewBox="0 0 {W:.0f} {H:.0f}" xmlns="http://www.w3.org/2000/svg" class="dg">',
           '<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           '<path d="M0,0 L10,5 L0,10 z" fill="#475569"/></marker>'
           '<marker id="ara" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           '<path d="M0,0 L10,5 L0,10 z" fill="#DB2777"/></marker></defs>']
    labels = []
    rects = {k: (PAD + v[0] * CW - 10, PAD + v[1] * RH - 8, PAD + v[0] * CW + BW + 10, PAD + v[1] * RH + BH + 8) for k, v in nodes.items()}

    def seg_hits(p, q, skip):
        for k, (x0, y0, x1, y1) in rects.items():
            if k in skip:
                continue
            # sample along the segment
            for t in [i / 40 for i in range(1, 40)]:
                x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                if x0 < x < x1 and y0 < y < y1:
                    return True
        return False

    for e in edges:
        a, b = e[0], e[1]
        lab = e[2] if len(e) > 2 else ""
        style = e[3] if len(e) > 3 else ""
        ax, ay = box_center(nodes[a]); bx, by = box_center(nodes[b])
        col = "#DB2777" if "a" in style else "#475569"
        dash = ' stroke-dasharray="5,3"' if "a" in style else ""
        mk = "ara" if "a" in style else "ar"
        start = f' marker-start="url(#{mk})"' if "b" in style else ""
        x1, y1 = clip(ax, ay, bx, by); x2, y2 = clip(bx, by, ax, ay)
        pts = [(x1, y1), (x2, y2)]
        if seg_hits((ax, ay), (bx, by), {a, b}):
            # try elbow routes
            for corner, first in (((bx, ay), "h"), ((ax, by), "v")):
                if not seg_hits((ax, ay), corner, {a, b}) and not seg_hits(corner, (bx, by), {a, b}):
                    if first == "h":
                        sx = ax + (BW / 2 + 3) * (1 if bx > ax else -1); sp = (sx, ay)
                        ey = by + (BH / 2 + 3) * (-1 if by > ay else 1); ep = (bx, ey)
                    else:
                        sy = ay + (BH / 2 + 3) * (1 if by > ay else -1); sp = (ax, sy)
                        ex = bx + (BW / 2 + 3) * (-1 if bx > ax else 1); ep = (ex, by)
                    pts = [sp, corner, ep]
                    break
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        out.append(f'<polyline points="{d}" fill="none" stroke="{col}" stroke-width="1.3"{dash} marker-end="url(#{mk})"{start}/>')
        if lab:
            if len(pts) == 3:
                mx, my = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
                if abs(pts[0][0] - pts[1][0]) < 30:
                    mx, my = (pts[1][0] + pts[2][0]) / 2, (pts[1][1] + pts[2][1]) / 2
            else:
                mx, my = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
            tw = 5.2 * len(lab) + 6
            seg = math.dist(pts[0], pts[1]) if len(pts) == 2 else 999
            if seg < tw + 14:
                my -= 13
            labels.append(f'<rect x="{mx - tw/2:.1f}" y="{my - 7:.1f}" width="{tw:.1f}" height="13" rx="3" fill="#fff" opacity="0.92"/>'
                          f'<text x="{mx:.1f}" y="{my + 3:.1f}" class="el" fill="{col}">{esc(lab)}</text>')
    for nid, n in nodes.items():
        c, r, label, kind = n
        f, s, t = KIND[kind]
        x, y = PAD + c * CW, PAD + r * RH
        rx = 14 if kind == "db" else (2 if kind == "queue" else 7)
        out.append(f'<rect x="{x}" y="{y}" width="{BW}" height="{BH}" rx="{rx}" fill="{f}" stroke="{s}" stroke-width="1.4"/>')
        if kind == "queue":
            for k in (1, 2):
                out.append(f'<line x1="{x + BW - 4*k}" y1="{y+4}" x2="{x + BW - 4*k}" y2="{y+BH-4}" stroke="{s}" stroke-width="1" opacity="0.6"/>')
        lines = label.split("\n")
        y0 = y + BH / 2 - (len(lines) - 1) * 6 + 4
        for i, ln in enumerate(lines):
            out.append(f'<text x="{x + BW/2}" y="{y0 + i*12:.1f}" class="nl" fill="{t}">{esc(ln)}</text>')
    out += labels
    out.append("</svg>")
    return "\n".join(out)


def ul(items):
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def ol(items):
    return "<ol>" + "".join(f"<li>{i}</li>" for i in items) + "</ol>"


LEGEND = "".join(
    f'<span class="lg"><i style="background:{KIND[k][0]};border-color:{KIND[k][1]}"></i>{n}</span>'
    for k, n in [("client", "Client"), ("edge", "Edge / LB / gateway"), ("svc", "Service"), ("cache", "Cache"),
                 ("db", "Database / store"), ("queue", "Queue / stream"), ("ext", "External")]
) + '<span class="lg"><b style="color:#DB2777">- - &gt;</b> async</span>'


def card(i, s):
    return f"""
<section class="page">
  <header><div class="num">{i:02d}</div><div><h1>{esc(s['title'])}</h1>
  <div class="sub">{esc(s['tag'])}</div></div></header>
  <div class="top"{' style="height:74mm"' if s.get('pitch') else ''}>
    <div class="diagram">{svg(s)}<div class="legend">{LEGEND}</div></div>
  </div>
  {f'<div class="pitch"><b>60-second pitch</b> {esc(s["pitch"])}</div>' if s.get('pitch') else ''}
  <div class="bottom">
    <div class="col flows"{' style="flex:1.75"' if s.get('pitch') else ''}><h2>Flows to remember</h2>{''.join(f'<div class="flow"><b>{esc(t)}</b>{ol(st)}</div>' for t, st in s['flows'])}</div>
    <div class="col notes"><h2>Key notes</h2>{ul(s['notes'])}</div>
    <div class="col red"><h2>RED &middot; services</h2><div class="hint">Rate · Errors · Duration</div>{ul(s['red'])}</div>
    <div class="col use"><h2>USE &middot; resources</h2><div class="hint">Utilization · Saturation · Errors</div>{ul(s['use'])}</div>
    <div class="col logs"><h2>Logs &amp; alerts</h2>{ul(s['logs'])}</div>
  </div>
  <footer>System Design Cue Cards &middot; {esc(s['title'])} <span>{i + 2}</span></footer>
</section>"""


CSS = """
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: 'DejaVu Sans', 'Liberation Sans', Arial, sans-serif; color: #0F172A; }
.page { width: 297mm; height: 210mm; padding: 9mm 11mm 7mm; page-break-after: always; position: relative; overflow: hidden; display: flex; flex-direction: column; }
header { display: flex; align-items: center; gap: 10px; border-bottom: 2px solid #0F172A; padding-bottom: 5px; }
.num { font-size: 22px; font-weight: 700; color: #fff; background: #0F172A; border-radius: 6px; padding: 2px 8px; }
h1 { font-size: 19px; margin: 0; }
.sub { font-size: 10.5px; color: #475569; margin-top: 1px; }
.top { display: flex; margin-top: 5px; height: 88mm; }
.diagram { flex: 1.65; border: 1px solid #E2E8F0; border-radius: 8px; padding: 4px; display: flex; flex-direction: column; }
.dg { width: 100%; flex: 1; min-height: 0; }
.nl { font-size: 11.5px; text-anchor: middle; font-weight: 600; }
.el { font-size: 9px; text-anchor: middle; font-style: italic; }
.legend { font-size: 7.4px; color: #475569; display: flex; flex-wrap: wrap; gap: 8px; padding: 2px 4px 0; }
.lg i { display: inline-block; width: 9px; height: 9px; border: 1.2px solid; border-radius: 2px; margin-right: 3px; vertical-align: -1px; }
.side { flex: 1; overflow: hidden; }
h2 { font-size: 11.5px; text-transform: uppercase; letter-spacing: .04em; margin: 0 0 3px; color: #0F172A; }
h2 span { text-transform: none; letter-spacing: 0; font-weight: 400; color: #64748B; font-size: 8.5px; }
.flows { flex: 1.35; background: #FAF5FF; border-top: 3px solid #7C3AED; padding-top: 5px; }
.pitch { margin-top: 5px; background: #0F172A; color: #F8FAFC; border-radius: 6px; padding: 5px 9px; font-size: 9.6px; line-height: 1.35; }
.pitch b { color: #C4B5FD; text-transform: uppercase; font-size: 9px; letter-spacing: .05em; margin-right: 4px; }
.hint { font-size: 8.5px; color: #64748B; margin: -2px 0 2px; }
.flow { background: #fff; border-left: 3px solid #7C3AED; border-radius: 4px; padding: 4px 6px; margin-bottom: 5px; }
.flow b { font-size: 11px; }
ol, ul { margin: 2px 0 0; padding-left: 15px; }
li { font-size: 9.9px; line-height: 1.32; margin-bottom: 1px; }
.bottom { display: flex; gap: 8px; margin-top: 7px; flex: 1; min-height: 0; }
.col { flex: 1; border-radius: 6px; padding: 5px 7px; overflow: hidden; }
.notes { flex: 1.35; background: #F8FAFC; border-top: 3px solid #0F172A; }
.red { background: #FEF2F2; border-top: 3px solid #DC2626; }
.use { background: #EFF6FF; border-top: 3px solid #2563EB; }
.logs { background: #F0FDF4; border-top: 3px solid #16A34A; }
footer { font-size: 7.5px; color: #94A3B8; margin-top: 4px; display: flex; justify-content: space-between; }
code { font-size: 8.4px; background: #E2E8F0; padding: 0 2px; border-radius: 2px; }
"""


def guide_inner():
    return f"""  <h1>How to read a card + RED vs USE</h1>
  <div class="sub">Learn this page once. Each card only lists what is special for that system.</div>
  <div class="bottom" style="flex:0 0 auto;margin-top:10px">
    <div class="col red"><h2>RED &middot; for each service / endpoint</h2>
      {ul(["<b>Rate</b>: requests per second (QPS / RPS) for each endpoint.",
           "<b>Errors</b>: failed requests per second, or error % (4xx vs 5xx).",
           "<b>Duration</b>: latency distribution. Track p50, p95, p99, not the average.",
           "Use RED for <b>request-driven</b> things: APIs, gateways, workers that handle jobs.",
           "RED tells you: <b>are the users happy?</b>"])}</div>
    <div class="col use"><h2>USE &middot; for each resource</h2>
      {ul(["<b>Utilization</b>: % of time or capacity in use (CPU %, disk %, connections in use).",
           "<b>Saturation</b>: work that waits (queue length, consumer lag, thread-pool queue, swap).",
           "<b>Errors</b>: resource error events (disk I/O errors, OOM kills, dropped packets, replication errors).",
           "Use USE for <b>resources</b>: CPU, memory, disk, network, DB, cache, queue, connection pools.",
           "USE tells you: <b>why are they unhappy?</b>"])}</div>
    <div class="col logs"><h2>Logs, traces, alerts</h2>
      {ul(["Logs: structured JSON. Always include <code>trace_id</code>, <code>user_id</code>, <code>request_id</code>, latency, status.",
           "Traces: follow one request across all services (OpenTelemetry).",
           "Alert on SLO burn (symptoms) first. Use USE alerts to find the cause.",
           "Do not log secrets, tokens, card numbers or full personal data."])}</div>
  </div>
  <div class="bottom" style="flex:0 0 auto;margin-top:8px">
    <div class="col notes"><h2>Baseline for every system (not repeated on each card)</h2>
      {ul(["Load balancer: RPS, 5xx, p99, healthy host count.",
           "Hosts: CPU, memory, disk, network, GC pauses.",
           "DB: QPS, slow queries, connections in use, replication lag, lock waits.",
           "Cache: hit ratio, evictions, memory %, p99 GET latency.",
           "Queue: produce/consume rate, consumer lag, DLQ size.",
           "Deploys: mark each deploy on dashboards; compare error rate before and after."])}</div>
    <div class="col notes"><h2>Diagram legend</h2><div class="legend" style="font-size:9px;gap:12px">{LEGEND}</div>
      {ul(["Solid arrow: synchronous call.", "Dashed pink arrow: asynchronous (queue, event, push).",
           "The diagrams show the final design. Draw the simple version first in an interview, then evolve it."])}</div>
    <div class="col notes"><h2>Recall method</h2>
      {ul(["1. Say the one-line idea (the subtitle).", "2. Draw the diagram from left to right.",
           "3. Walk the main flow. 4. Say 2 trade-offs.", "5. Say 3 metrics: one RED, one USE, one business metric."])}</div>
  </div>
"""


def cover():
    items = "".join(f"<li><b>{i:02d}</b> {esc(s['title'])}</li>" for i, s in enumerate(SYSTEMS, 1))
    return f"""
<section class="page cover">
  <h1 style="font-size:30px;margin-top:6mm">System Design Cue Cards</h1>
  <div class="sub" style="font-size:12px">{len(SYSTEMS)} systems &middot; one card each: diagram, flows, key notes, RED/USE metrics, logs and alerts.</div>
  <ol class="toc">{items}</ol>
  <footer>System Design Cue Cards <span>1</span></footer>
</section>
<section class="page">
{guide_inner()}  <footer>System Design Cue Cards <span>2</span></footer>
</section>"""


SCREEN_CSS = """
@media screen {
  body { background: #F1F5F9; }
  .page { width: auto; max-width: 1200px; height: auto; margin: 16px auto; background: #fff; border-radius: 12px;
          box-shadow: 0 1px 3px rgba(15,23,42,.12); overflow: visible; padding: 22px 26px; }
  .top { height: auto !important; }
  .dg { height: auto; }
  .bottom { flex-wrap: wrap; }
  .col { min-width: 210px; flex: 1 1 210px !important; }
  li { font-size: 14px; } .flow b { font-size: 14px; } h2 { font-size: 13px; } .hint { font-size: 11px; }
  .pitch { font-size: 14px; } .sub { font-size: 14px; } h1 { font-size: 24px; }
  .legend { font-size: 10px; }
  footer { display: none; }
}
@media screen and (max-width: 720px) { .page { padding: 14px; border-radius: 0; margin: 0 0 8px; }
  .diagram { overflow-x: auto; } .dg { min-width: 760px; } }
.site-head { max-width: 1200px; margin: 0 auto; padding: 22px 26px 4px; display: flex; gap: 14px; align-items: center; flex-wrap: wrap; }
.site-head a.brand { font-weight: 700; font-size: 18px; color: #0F172A; text-decoration: none; }
.site-head .sp { flex: 1; }
.btn { display: inline-block; background: #0F172A; color: #fff; padding: 8px 14px; border-radius: 8px; text-decoration: none; font-size: 14px; }
.btn.alt { background: #fff; color: #0F172A; border: 1px solid #CBD5E1; }
.hero { max-width: 1200px; margin: 0 auto; padding: 10px 26px 0; }
.hero p { font-size: 16px; color: #334155; max-width: 760px; }
.search { width: 100%; max-width: 420px; padding: 9px 12px; border: 1px solid #CBD5E1; border-radius: 8px; font-size: 15px; }
.grid { max-width: 1200px; margin: 14px auto 30px; padding: 0 26px; display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.tile { background: #fff; border: 1px solid #E2E8F0; border-radius: 10px; padding: 12px 14px; text-decoration: none; color: #0F172A; display: block; }
.tile:hover { border-color: #7C3AED; box-shadow: 0 2px 8px rgba(124,58,237,.15); }
.tile b { color: #7C3AED; margin-right: 6px; }
.tile .t { font-weight: 700; font-size: 15px; }
.tile .d { font-size: 13px; color: #475569; margin-top: 4px; }
.nav { max-width: 1200px; margin: 0 auto; padding: 0 26px 30px; display: flex; justify-content: space-between; gap: 10px; }
.foot { max-width: 1200px; margin: 0 auto 30px; padding: 0 26px; font-size: 12px; color: #64748B; }
@media print { .site-head, .nav, .foot { display: none; } }
"""

TOC_CSS = ".toc{columns:3;font-size:12px;margin-top:8mm} .toc li{font-size:11.5px;list-style:none;margin-bottom:5px} .toc b{color:#7C3AED;margin-right:6px}"
PDF_NAME = "system-design-cue-cards.pdf"


def slug(i, s):
    return f"{i:02d}-" + re.sub(r"[^a-z0-9]+", "-", s["title"].lower()).strip("-")


def page(title, body, depth=0):
    up = "../" * depth
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><link rel="stylesheet" href="{up}assets/style.css"></head><body>
<div class="site-head"><a class="brand" href="{up}index.html">System Design Cue Cards</a><span class="sp"></span>
<a class="btn alt" href="{up}guide.html">RED vs USE guide</a><a class="btn" href="{up}{PDF_NAME}">Download PDF</a></div>
{body}
<div class="foot">Personal study notes. Diagrams and text are simplified for revision; check details before you rely on them. Licensed <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</div>
</body></html>"""


def build_site():
    if os.path.isdir(DOCS):
        shutil.rmtree(DOCS)
    os.makedirs(os.path.join(DOCS, "cards")); os.makedirs(os.path.join(DOCS, "assets"))
    open(os.path.join(DOCS, ".nojekyll"), "w").close()
    open(os.path.join(DOCS, "assets", "style.css"), "w").write(CSS + TOC_CSS + SCREEN_CSS)
    tiles = "".join(
        f'<a class="tile" href="cards/{slug(i, s)}.html" data-q="{esc((s["title"] + " " + s["tag"]).lower())}">'
        f'<div class="t"><b>{i:02d}</b>{esc(s["title"])}</div><div class="d">{esc(s["tag"])}</div></a>'
        for i, s in enumerate(SYSTEMS, 1))
    index = f"""<div class="hero"><h1>System Design Cue Cards</h1>
<p>{len(SYSTEMS)} common system design problems. Each card has the final architecture diagram, the flows to remember,
key notes, and what to monitor: RED metrics for services, USE metrics for resources, and logs and alerts.</p>
<input class="search" id="q" placeholder="Filter cards, e.g. queue, CRDT, payments" aria-label="Filter cards"></div>
<div class="grid" id="grid">{tiles}</div>
<script>
document.getElementById('q').addEventListener('input', e => {{
  const v = e.target.value.toLowerCase().trim();
  document.querySelectorAll('#grid .tile').forEach(t => t.style.display = t.dataset.q.includes(v) ? '' : 'none');
}});
</script>"""
    open(os.path.join(DOCS, "index.html"), "w").write(page("System Design Cue Cards", index))
    open(os.path.join(DOCS, "guide.html"), "w").write(
        page("RED vs USE guide", f'<section class="page">{guide_inner()}</section>'))
    n = len(SYSTEMS)
    for i, s in enumerate(SYSTEMS, 1):
        prev = f'<a class="btn alt" href="{slug(i-1, SYSTEMS[i-2])}.html">&larr; {esc(SYSTEMS[i-2]["title"])}</a>' if i > 1 else "<span></span>"
        nxt = f'<a class="btn alt" href="{slug(i+1, SYSTEMS[i])}.html">{esc(SYSTEMS[i]["title"])} &rarr;</a>' if i < n else "<span></span>"
        body = card(i, s) + f'<div class="nav">{prev}{nxt}</div>'
        open(os.path.join(DOCS, "cards", slug(i, s) + ".html"), "w").write(page(s["title"] + " - System Design Cue Cards", body, depth=1))


def build_pdf():
    body = cover() + "".join(card(i, s) for i, s in enumerate(SYSTEMS, 1))
    doc = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}{TOC_CSS}</style></head><body>{body}</body></html>"
    tmp = os.path.join(ROOT, "build-print.html")
    open(tmp, "w").write(doc)
    with sync_playwright() as p:
        exe = os.environ.get("CHROME_PATH")
        b = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        pg = b.new_page()
        pg.goto("file://" + tmp)
        pg.pdf(path=os.path.join(DOCS, PDF_NAME), format="A4", landscape=True, print_background=True,
               margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
        b.close()
    os.remove(tmp)


if __name__ == "__main__":
    build_site()
    build_pdf()
    print(f"Built {len(SYSTEMS)} cards into {DOCS}")

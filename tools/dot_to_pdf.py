"""Render a Graphviz .dot file to PDF with correct Thai text.

Graphviz's own PDF output on macOS places Thai vowels and tone marks wrongly. This script lets
Graphviz do the layout (SVG), then prints the SVG to PDF with the Chrome or Edge already on the
machine, which shapes Thai correctly. Needs `dot` on the PATH and the TH Sarabun New font installed.

    python tools/dot_to_pdf.py tools/diagrams/user-flow-tester.dot figures/ch3-methodology/user-flow-tester.pdf
"""
import os, pathlib, re, shutil, subprocess, sys, tempfile

BROWSERS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "google-chrome", "chromium", "microsoft-edge",
]


def browser():
    for b in BROWSERS:
        if pathlib.Path(b).exists() or shutil.which(b):
            return b
    sys.exit("No Chrome or Edge found")


def _attrs(text, head):
    """Attribute list of the first statement that starts with `head` in `dot -Tdot` output."""
    m = re.search(rf"(?m)^\s*{head}\s*\[([^\]]*)\]", text)
    return m


def _pt(attrs, key, default=None):
    m = re.search(rf'\b{key}="?([\d.,-]+)"?', attrs)
    if m is None:
        if default is None:
            sys.exit(f"dot_to_pdf: no {key}= in [{attrs}]")
        return default
    return [float(v) for v in m.group(1).split(",")]


def _default_width(laid):
    """Graphviz writes a node's width only when it differs from the `node [width=...]` default
    (newer versions, e.g. on CI), so fall back to that default, then to Graphviz's own 0.75in."""
    m = _attrs(laid, "node")
    return _pt(m.group(1), "width", [0.75]) if m else [0.75]


def _svg_pt(x, y):
    """dot coordinates -> the coordinates dot -Tsvg writes (y grows downwards, so it is negated)."""
    return f"{x:.1f},{-y:.1f}"


def _replace_edge(svg, tail, head, d, arrow, dx=0.0, dy=0.0):
    """Swap the path, arrowhead and label offset of edge tail->head in dot's SVG."""
    g = re.search(rf'(?s)<g id="edge\d+" class="edge">\s*<title>{tail}&#45;&gt;{head}</title>(.*?)</g>', svg)
    if g is None:
        sys.exit(f"dot_to_pdf: edge {tail}->{head} not found in the SVG")
    body = re.sub(r'(<path[^>]*\bd=")[^"]*"', lambda m: m.group(1) + d + '"', g.group(1), count=1)
    body = re.sub(r'(<polygon[^>]*\bpoints=")[^"]*"', lambda m: m.group(1) + arrow + '"', body, count=1)
    body = re.sub(r'(<text[^>]*\bx=")([\d.-]+)("[^>]*\by=")([\d.-]+)"',
                  lambda m: f'{m.group(1)}{float(m.group(2)) + dx:.1f}{m.group(3)}{float(m.group(4)) + dy:.1f}"',
                  body)
    return svg[:g.start(1)] + body + svg[g.end(1):]


def _loopwest(svg, laid, dw):
    """Edges marked loopwest=true leave the tail's left side, run up (or down) a channel left of
    every node they pass, and enter the head from its left: a clean return loop such as
    "next round" back to the top of a flow, which dot otherwise threads through the nodes."""
    nodes = {}
    for name, a in re.findall(r'(?m)^\s*(\w+)\s*\[([^\]]*\bpos="[\d.,-]+"[^\]]*)\]', laid):
        if name in ("node", "edge", "graph"):
            continue
        (x, y), w = _pt(a, "pos"), _pt(a, "width", dw)[0] * 72
        nodes[name] = (x, y, w)
    bbs = [[float(v) for v in b.split(",")] for b in re.findall(r'bb="([\d.,-]+)"', laid)[1:]]
    for tail, head in re.findall(r"(?m)^\s*(\w+)\s*->\s*(\w+)\s*\[[^\]]*loopwest=true", laid):
        (tx, ty, tw), (hx, hy, hw) = nodes[tail], nodes[head]
        lo, hi = min(ty, hy), max(ty, hy)
        passed = [x - w / 2 for x, y, w in nodes.values() if lo <= y <= hi]
        cl = max((b[0] for b in bbs if b[0] < tx < b[2] and b[1] < ty < b[3]), default=min(passed) - 20)
        cx = max(cl + 8, min(passed) - 16)
        sx, ex = tx - tw / 2, hx - hw / 2 - 6
        r = min(18.0, abs(hy - ty) / 4)
        up = 1 if hy > ty else -1
        d = (f"M{_svg_pt(sx, ty)} L{_svg_pt(cx + r, ty)} Q{_svg_pt(cx, ty)} {_svg_pt(cx, ty + up * r)} "
             f"L{_svg_pt(cx, hy - up * r)} Q{_svg_pt(cx, hy)} {_svg_pt(cx + r, hy)} L{_svg_pt(ex, hy)}")
        arrow = f"{_svg_pt(ex, hy + 2.1)} {_svg_pt(ex + 6, hy)} {_svg_pt(ex, hy - 2.1)} {_svg_pt(ex, hy + 2.1)}"
        svg = _replace_edge(svg, tail, head, d, arrow)
    return svg


def layout_svg(src):
    """Lay out with dot. Edges marked scurve=true are redrawn as one smooth S-shaped curve from the
    tail's right side to the head's left side, because dot bends long constraint=false edges into
    wobbly paths. The curve is computed from `dot -Tdot` coordinates and written straight into the
    `dot -Tsvg` output (no neato -n2: it fails on the older Graphviz that Ubuntu ships on CI)."""
    text = pathlib.Path(src).read_text(encoding="utf-8")
    svg = subprocess.run(["dot", "-Tsvg", src], check=True, capture_output=True, text=True).stdout
    if "scurve=true" not in text and "loopwest=true" not in text:
        return svg
    laid = subprocess.run(["dot", "-Tdot", src], check=True, capture_output=True, text=True).stdout
    laid = laid.replace("\\\n", "")
    dw = _default_width(laid)
    if "loopwest=true" in text:
        svg = _loopwest(svg, laid, dw)
    for tail, head in re.findall(r"(?m)^\s*(\w+)\s*->\s*(\w+)\s*\[[^\]]*scurve=true", laid):
        box = {}
        for n in (tail, head):
            a = _attrs(laid, n).group(1)
            (x, y), w = _pt(a, "pos"), _pt(a, "width", dw)[0] * 72
            box[n] = (x, y, w)
        tx, ty = box[tail][0] + box[tail][2] / 2, box[tail][1]
        hx, hy = box[head][0] - box[head][2] / 2, box[head][1]
        ex = hx - 6  # leave room for the arrowhead
        # Run the middle of the curve down the gap between the tail's and the head's clusters.
        bbs = [[float(v) for v in b.split(",")] for b in re.findall(r'bb="([\d.,-]+)"', laid)[1:]]
        left = min((b[2] for b in bbs if b[0] < tx < b[2] and b[1] < ty < b[3]), default=tx)
        right = max((b[0] for b in bbs if b[0] < hx < b[2] and b[1] < hy < b[3]), default=ex)
        gx, my = (left + right) / 2, (ty + hy) / 2
        d = (f"M{_svg_pt(tx, ty)} C{_svg_pt(gx, ty)} {_svg_pt(gx, ty)} {_svg_pt(gx, my)} "
             f"C{_svg_pt(gx, hy)} {_svg_pt(gx, hy)} {_svg_pt(ex, hy)}")
        arrow = f"{_svg_pt(ex, hy + 2.1)} {_svg_pt(hx, hy)} {_svg_pt(ex, hy - 2.1)} {_svg_pt(ex, hy + 2.1)}"
        # The label sits just inside the head cluster, beside the curve: shift dot's label by the difference.
        old_lp = _pt(_attrs(laid, rf"{tail}\s*->\s*{head}").group(1), "lp", [right + 28, my])
        dx, dy = right + 28 - old_lp[0], -(my - old_lp[1])
        g = re.search(rf'(?s)<g id="edge\d+" class="edge">\s*<title>{tail}&#45;&gt;{head}</title>(.*?)</g>', svg)
        if g is None:
            sys.exit(f"dot_to_pdf: edge {tail}->{head} not found in the SVG")
        body = re.sub(r'(<path[^>]*\bd=")[^"]*"', lambda m: m.group(1) + d + '"', g.group(1), count=1)
        body = re.sub(r'(<polygon[^>]*\bpoints=")[^"]*"', lambda m: m.group(1) + arrow + '"', body, count=1)
        body = re.sub(r'(<text[^>]*\bx=")([\d.-]+)("[^>]*\by=")([\d.-]+)"',
                      lambda m: f'{m.group(1)}{float(m.group(2)) + dx:.1f}{m.group(3)}{float(m.group(4)) + dy:.1f}"',
                      body)
        svg = svg[:g.start(1)] + body + svg[g.end(1):]
    return svg


def main(src, dst):
    svg = layout_svg(src)
    w, h = (float(x) for x in re.search(r'<svg width="([\d.]+)pt" height="([\d.]+)pt"', svg).groups())
    svg = svg[svg.index("<svg"):]
    html = (f"<!doctype html><meta charset='utf-8'><style>@page{{size:{w}pt {h}pt;margin:0}}"
            f"html,body{{margin:0}}svg{{display:block;width:{w}pt;height:{h}pt}}</style>{svg}")
    with tempfile.TemporaryDirectory() as tmp:
        page = pathlib.Path(tmp, "diagram.html"); page.write_text(html, encoding="utf-8")
        out = pathlib.Path(tmp, "diagram.pdf")
        # GitHub's Ubuntu runners block Chrome's sandbox (AppArmor), so CI runs without it.
        sandbox = ["--no-sandbox"] if os.environ.get("CI") else []
        subprocess.run([browser(), *sandbox, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={tmp}/profile", f"--print-to-pdf={out}", page.as_uri()],
                       check=True, capture_output=True)
        shutil.copy(out, dst)
    print(f"{dst}: {w:.0f} x {h:.0f} pt")


if __name__ == "__main__":
    main(*sys.argv[1:3])

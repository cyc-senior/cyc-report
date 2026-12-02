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


def layout_svg(src):
    """Lay out with dot. Edges marked scurve=true are redrawn as one smooth S-shaped curve from the
    tail's right side to the head's left side, because dot bends long constraint=false edges into
    wobbly paths. The fixed layout is then drawn with neato -n2."""
    text = pathlib.Path(src).read_text(encoding="utf-8")
    if "scurve=true" not in text:
        return subprocess.run(["dot", "-Tsvg", src], check=True, capture_output=True, text=True).stdout
    laid = subprocess.run(["dot", "-Tdot", src], check=True, capture_output=True, text=True).stdout
    laid = laid.replace("\\\n", "")
    dw = _default_width(laid)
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
        left = min((b[2] for b in bbs if b[0] < tx < b[2] and b[1] < ty < b[3]), key=lambda v: v, default=tx)
        right = max((b[0] for b in bbs if b[0] < hx < b[2] and b[1] < hy < b[3]), default=ex)
        gx, my = (left + right) / 2, (ty + hy) / 2
        k = abs(hy - ty) / 2 * 0.55
        pos = (f"e,{hx:.1f},{hy:.1f} {tx:.1f},{ty:.1f} {gx:.1f},{ty:.1f} {gx:.1f},{ty:.1f} "
               f"{gx:.1f},{my:.1f} {gx:.1f},{hy:.1f} {gx:.1f},{hy:.1f} {ex:.1f},{hy:.1f}")
        lp = f"{right + 28:.1f},{my:.1f}"  # label sits just inside the head cluster, beside the curve
        m = _attrs(laid, rf"{tail}\s*->\s*{head}")
        a = re.sub(r'\bpos="[^"]*"', f'pos="{pos}"', m.group(1))
        a = re.sub(r'\blp="[^"]*"', f'lp="{lp}"', a)
        laid = laid[:m.start(1)] + a + laid[m.end(1):]
    return subprocess.run(["neato", "-n2", "-Tsvg"], input=laid, check=True, capture_output=True,
                          text=True).stdout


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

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


def main(src, dst):
    svg = subprocess.run(["dot", "-Tsvg", src], check=True, capture_output=True, text=True).stdout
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

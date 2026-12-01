"""Render the diagram PDFs in figures/ch3-methodology from their sources.

    python tools/render_diagrams.py dot           # Graphviz diagrams (needs dot, Chrome/Edge, TH Sarabun New)
    python tools/render_diagrams.py tex           # TikZ sequence / use case diagrams (needs xelatex)
    python tools/render_diagrams.py changed BASE  # print the PDFs whose sources changed since commit BASE

CI (.github/workflows/build.yml) runs all three: it renders every diagram for the report build and
commits the PDFs whose sources changed. ER diagrams (tools/er_diagram.py) are not handled here.
"""
import pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = 'figures/ch3-methodology'
DIAGRAMS = 'tools/diagrams'


def dot_sources():
    """(source, output) for every Graphviz diagram."""
    pairs = [(f'{DIAGRAMS}/{p.name}', f'{OUT}/{p.stem}.pdf') for p in sorted((ROOT / DIAGRAMS).glob('*.dot'))]
    pairs.append(('tools/generation_pipeline.dot', f'{OUT}/generation-pipeline.pdf'))
    return pairs


def tex_sources():
    """(source, output) for every standalone TikZ diagram (the *-common.tex files are shared preambles)."""
    return [(f'{DIAGRAMS}/{p.name}', f'{OUT}/{p.stem}.pdf')
            for p in sorted((ROOT / DIAGRAMS).glob('*.tex')) if not p.stem.endswith('-common')]


def render_dot():
    for src, out in dot_sources():
        subprocess.run([sys.executable, 'tools/dot_to_pdf.py', src, out], cwd=ROOT, check=True)


def render_tex():
    for src, out in tex_sources():
        name = pathlib.Path(src).stem
        r = subprocess.run(['xelatex', '-interaction=nonstopmode', '-halt-on-error', f'{name}.tex'],
                           cwd=ROOT / DIAGRAMS, capture_output=True, text=True)
        if r.returncode:
            print(r.stdout[-3000:])
            sys.exit(f'xelatex failed on {src}')
        (ROOT / DIAGRAMS / f'{name}.pdf').replace(ROOT / out)
        print(f'{out}: rendered')


def changed(base):
    files = set(subprocess.run(['git', 'diff', '--name-only', base, 'HEAD'], cwd=ROOT, check=True,
                               capture_output=True, text=True).stdout.split())
    everything = 'tools/render_diagrams.py' in files  # a new renderer re-renders every diagram
    outs = set()
    for src, out in dot_sources():
        if everything or src in files or 'tools/dot_to_pdf.py' in files:
            outs.add(out)
    for src, out in tex_sources():
        prefix = pathlib.Path(src).stem.split('-')[0]  # seq-auth -> seq, uc-1-auth -> uc
        if everything or src in files or f'{DIAGRAMS}/{prefix}-common.tex' in files:
            outs.add(out)
    print('\n'.join(sorted(outs)))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'dot':
        render_dot()
    elif cmd == 'tex':
        render_tex()
    elif cmd == 'changed' and len(sys.argv) == 3:
        changed(sys.argv[2])
    else:
        sys.exit(__doc__)

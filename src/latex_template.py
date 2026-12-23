from pathlib import Path

from src.template_engine import render_template


def get_preamble(preamble_path: str = None, config: dict = None, doc_title: str = "") -> list[str]:
    if preamble_path is None:
        preamble_path = str(Path(__file__).parent / "template" / "preamble.tex")

    with open(preamble_path, "r", encoding="utf-8") as f:
        content = f.read()

    if config:
        content = render_template(content, config)

    lines = content.splitlines()
    if doc_title:
        lines.append(f"\\title{{{doc_title}}}")
    lines.append("\\begin{document}")
    if doc_title:
        lines.append("\\maketitle")
    lines.append("\\tableofcontents")
    lines.append("\\vspace{2em}")
    return lines

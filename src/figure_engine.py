import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


_FIGURE_HEADINGS = "Figure|Diagram|Circuit|Truth Table|Plot|Graph"

_CONDA_PYTHON = None

def _get_conda_python(env_name: str = "obsidian") -> str:
    global _CONDA_PYTHON
    if _CONDA_PYTHON is not None:
        return _CONDA_PYTHON
    try:
        r = subprocess.run(
            ["conda", "run", "-n", env_name, "which", "python"],
            capture_output=True, text=True,
        )
        if r.returncode == 0:
            _CONDA_PYTHON = r.stdout.strip()
        else:
            _CONDA_PYTHON = sys.executable
    except FileNotFoundError:
        _CONDA_PYTHON = sys.executable
    return _CONDA_PYTHON


def _extract_caption(before: str, after: str) -> str:
    parts = [p.strip() for p in (before, after) if p.strip()]
    return " — ".join(parts)


def _escape_latex_caption(text: str) -> str:
    text = re.sub(r'\*\*(.+?)\*\*', r'\\textbf{\1}', text)
    return text.replace("%", "\\%").replace("#", "\\#").replace("_", "\\_").replace("&", "\\&")


def _process_mpl_block(code: str, output_path: Path, preamble: str, postamble: str) -> bool:
    output_path = output_path.resolve()
    full_code = f"{preamble}\n{code}\n{postamble}"
    tmp_path = output_path.with_suffix(".py")
    tmp_path.write_text(full_code, encoding="utf-8")
    env = {**os.environ, "OBSIDIAN_OUTFILE": str(output_path)}
    out_dir = output_path.parent
    before = set(out_dir.glob("*.pdf"))
    python = _get_conda_python()
    try:
        result = subprocess.run(
            [python, str(tmp_path)],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(out_dir),
        )
    except FileNotFoundError:
        return False
    if result.returncode != 0:
        return False
    after = set(out_dir.glob("*.pdf"))
    new = after - before
    if output_path.exists():
        return True
    if new:
        generated = max(new, key=lambda p: p.stat().st_mtime)
        shutil.move(str(generated), str(output_path))
        return True
    return False


def _process_latex_block(code: str, output_path: Path, compiler: str) -> bool:
    if "\\documentclass" not in code:
        code = "\\documentclass[preview]{standalone}\n" + code
    tex_path = output_path.with_suffix(".tex")
    tex_path.write_text(code, encoding="utf-8")
    try:
        result = subprocess.run(
            [compiler, "-interaction=nonstopmode", "-output-directory",
             str(tex_path.parent), tex_path.name],
            capture_output=True,
            text=True,
        )
        pdf_path = output_path.with_suffix(".pdf")
        return result.returncode == 0 and pdf_path.exists()
    except FileNotFoundError:
        return False


def process_figure_blocks(
    raw_md: str,
    note_stem: str,
    output_dir: str,
    figures_dir: str,
    mpl_preamble: str = "",
    mpl_postamble: str = "",
    latex_compiler: str = "pdflatex",
) -> str:
    abs_fig_dir = Path(output_dir) / figures_dir
    abs_fig_dir.mkdir(parents=True, exist_ok=True)

    pattern = re.compile(
        r"^(#+)\s+(?:" + _FIGURE_HEADINGS + r")\s*\n"
        r"(.*?)"
        r"```(mpl|latex)\s*\n"
        r"(.*?)"
        r"```\s*\n"
        r"(.*?)"
        r"(?=^#+\s|\Z)",
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )

    counter = [0]

    def _replacer(match):
        lang = match.group(3).lower()
        code = match.group(4)
        caption = _extract_caption(match.group(2), match.group(5))
        counter[0] += 1
        fig_stem = f"{note_stem}_fig{counter[0]}"

        if lang == "mpl":
            success = _process_mpl_block(code, abs_fig_dir / f"{fig_stem}.pdf",
                                         mpl_preamble, mpl_postamble)
            ext = ".pdf"
        else:
            success = _process_latex_block(code, abs_fig_dir / fig_stem, latex_compiler)
            ext = ".pdf"

        if not success:
            return f"% Error: {lang} figure generation failed for {fig_stem}"

        safe_caption = _escape_latex_caption(caption)
        return (
            f"\n\n"
            f"\\begin{{figure}}[htbp]\n"
            f"\\centering\n"
            f"\\includegraphics{{{figures_dir}/{fig_stem}{ext}}}\n"
            f"\\caption{{{safe_caption}}}\n"
            f"\\label{{fig:{fig_stem}}}\n"
            f"\\end{{figure}}"
            f"\n\n"
        )

    return pattern.sub(_replacer, raw_md)

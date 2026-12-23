import re
import shutil
import pypandoc
from pathlib import Path

from src.utils import get_safe_label
from src.figure_engine import process_figure_blocks


def resolve_wikilinks(raw_md: str, valid_paths: set, label_prefix: str = "sec:") -> str:
    def _replacer(match):
        content = match.group(1)
        if "|" in content:
            path, alias = content.split("|", 1)
        else:
            path = content
            alias = path.split("/")[-1]

        path = path.strip()
        alias = alias.strip()

        if path not in valid_paths:
            return alias

        safe_label = get_safe_label(path, label_prefix)
        return f"`\\hyperref[{safe_label}]{{{alias}}}`{{=latex}}"

    return re.sub(r"(?<!!)\[\[(.*?)\]\]", _replacer, raw_md)


def _get_note_type(vault_path: Path, obsidian_path: str) -> str | None:
    direct = vault_path / f"{obsidian_path}.md"
    if direct.exists():
        md_file = direct
    else:
        matches = list(vault_path.rglob(f"{obsidian_path}.md"))
        if not matches:
            return None
        md_file = matches[0]
    content = md_file.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not m:
        return None
    tm = re.search(r"^type\s*:\s*(\S+)", m.group(1), re.MULTILINE)
    return tm.group(1).lower() if tm else None


def preprocess_proof_note(
    raw_md: str, alias: str, valid_paths: set, vault_path: Path, label_prefix: str = "sec:",
) -> str:
    combined = re.compile(
        r"^#\s+To\s+Prove\s*\n+(.*?)"
        r"^#\s+Proof\s*\n+(.*?)(?=^#+\s|\Z)",
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    m = combined.search(raw_md)
    if not m:
        return raw_md

    to_prove_content = m.group(1).strip()
    proof_body = m.group(2).strip()

    hyperref = None
    wm = re.search(r"\[\[(.*?)\]\]", to_prove_content)
    if wm:
        link = wm.group(1)
        if "|" in link:
            path, link_alias = link.split("|", 1)
        else:
            path = link
            link_alias = path.split("/")[-1]
        path = path.strip()
        link_alias = link_alias.strip()
        stem = path.split("/")[-1]
        matched_path = path if path in valid_paths else None
        if matched_path is None:
            for vp in valid_paths:
                if vp.split("/")[-1] == stem:
                    matched_path = vp
                    break
        if matched_path:
            safe_label = get_safe_label(matched_path, label_prefix)
            note_type = _get_note_type(vault_path, matched_path)
            if note_type:
                prefix = note_type.capitalize()
            else:
                prefix = link_alias
            hyperref = f"{{\\hyperref[{safe_label}]{{{prefix}~\\ref*{{{safe_label}}}}}}}"

    if alias and hyperref:
        proof_title = f"{alias}, Ref.~{hyperref}"
    elif alias:
        proof_title = alias
    elif hyperref:
        proof_title = f"See {hyperref}"
    else:
        proof_title = None

    title_opt = f"[{proof_title}]" if proof_title else ""
    combined_block = (
        f"\n\n`\\begin{{proof}}{title_opt}`{{=latex}}\n\n"
        f"{proof_body}\n\n"
        f"`\\end{{proof}}`{{=latex}}\n\n"
    )
    return combined.sub(lambda _: combined_block, raw_md, count=1)


def encapsulate_math_blocks(raw_md: str, alias: str = None, theorem_types: list = None) -> str:
    types = theorem_types or [
        "definition", "theorem", "proof", "lemma",
        "corollary", "proposition", "remark", "example",
    ]
    types_pattern = "|".join(t.capitalize() for t in types)
    pattern = re.compile(
        rf"^(#+)\s+({types_pattern})"
        r"(.*?)\n+(.*?)(?=^#+\s|\Z)",
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )

    def _replacer(match):
        keyword = match.group(2).capitalize()
        extra_title = match.group(3).strip()
        content = match.group(4).strip()

        opt_title = alias if alias else (extra_title if extra_title else None)

        env_name = keyword.lower()
        env_open = f"\\begin{{{env_name}}}[{opt_title}]" if opt_title else f"\\begin{{{env_name}}}"
        return (
            f"\n\n`{env_open}`{{=latex}}\n\n"
            f"{content}\n\n"
            f"`\\end{{{env_name}}}`{{=latex}}\n\n"
        )

    return pattern.sub(_replacer, raw_md)


def process_algorithm_blocks(raw_md: str) -> str:
    _ALGORITHM_RE = re.compile(
        r"```latex\s*\n"
        r".*?"
        r"(\\begin\{algorithm\})"
        r"(?:\[.*?\])?"
        r"\s*\n"
        r"(.*?)"
        r"(\\end\{algorithm\})"
        r".*?"
        r"```\s*\n",
        re.DOTALL | re.IGNORECASE,
    )
    return _ALGORITHM_RE.sub(r"\1[H]\n\2\n\3\n\n", raw_md)


def _escape_caption(text: str) -> str:
    text = re.sub(r'\*\*(.+?)\*\*', r'\\textbf{\1}', text)
    return text.replace("%", "\\%").replace("#", "\\#")


def process_image_embeds(raw_md: str, vault_path: Path, figure_config: dict) -> str:
    abs_fig_dir = Path(figure_config["output_dir"]) / figure_config["figures_dir"]
    abs_fig_dir.mkdir(parents=True, exist_ok=True)
    note_stem = figure_config["note_stem"]

    counter = [0]

    def _resolve_and_copy(embed_path: str) -> str | None:
        candidate = vault_path / embed_path
        if candidate.exists():
            counter[0] += 1
            stem = f"{note_stem}_img{counter[0]}{candidate.suffix}"
            dest = abs_fig_dir / stem
            shutil.copy2(candidate, dest)
            return f"{figure_config['figures_dir']}/{stem}"
        return None

    def _replacer(match):
        path_part = match.group(1)
        if "|" in path_part:
            embed_path, _ = path_part.split("|", 1)
        else:
            embed_path = path_part
        embed_path = embed_path.strip()

        rel = _resolve_and_copy(embed_path)
        if rel is None:
            return f"% Error: image not found at {embed_path}"

        caption = match.group(2).strip() if match.group(2) else ""
        if caption:
            caption = _escape_caption(caption)

        if caption:
            return (
                f"\n\n"
                f"\\begin{{figure}}[htbp]\n"
                f"\\centering\n"
                f"\\includegraphics{{{rel}}}\n"
                f"\\caption{{{caption}}}\n"
                f"\\end{{figure}}"
                f"\n\n"
            )
        else:
            return (
                f"\n\n"
                f"\\begin{{figure}}[htbp]\n"
                f"\\centering\n"
                f"\\includegraphics{{{rel}}}\n"
                f"\\end{{figure}}"
                f"\n\n"
            )

    return re.sub(
        r'!\[\[([^\]]+)\]\]\n+([^\n]+(?:\n[^\n]+)*?)(?=\n\n|$)',
        _replacer,
        raw_md,
    )


def _unwrap_display_math(latex: str) -> str:
    envs = '|'.join(['align', 'gather', 'multline', 'flalign'])
    pattern = re.compile(
        r'\\\[\s*(\\begin\{(?:' + envs + r')\*?\}.*?\\end\{(?:' + envs + r')\*?\})\s*\\\]',
        re.DOTALL,
    )
    return pattern.sub(r'\1', latex)


def process_inline_text(text: str, valid_paths: set, label_prefix: str = "sec:") -> str:
    text = resolve_wikilinks(text, valid_paths, label_prefix)
    return pypandoc.convert_text(
        text, "latex", format="markdown", extra_args=["--wrap=none"],
    )


def process_markdown_note(
    md_file_path: Path,
    vault_path: Path,
    valid_paths: set,
    depth: int,
    figure_config: dict = None,
    alias: str = None,
    pandoc_args: list = None,
    pandoc_format: str = "markdown",
    pandoc_output_format: str = "latex",
    label_prefix: str = "sec:",
    theorem_types: list = None,
    is_proof_note: bool = False,
) -> str:
    if not md_file_path.exists():
        return f"% Error: Source note not found at {md_file_path}"

    raw_md = md_file_path.read_text(encoding="utf-8")

    if is_proof_note:
        raw_md = preprocess_proof_note(raw_md, alias, valid_paths, vault_path, label_prefix)

    raw_md = resolve_wikilinks(raw_md, valid_paths, label_prefix)
    raw_md = encapsulate_math_blocks(raw_md, alias, theorem_types)
    raw_md = process_algorithm_blocks(raw_md)

    if figure_config:
        raw_md = process_figure_blocks(raw_md, **figure_config)
        raw_md = process_image_embeds(raw_md, vault_path, figure_config)

    args = list(pandoc_args or ["--biblatex", "--wrap=none", "--no-highlight"])
    args.append(f"--shift-heading-level-by={depth}")

    latex_fragment = pypandoc.convert_text(
        raw_md,
        pandoc_output_format,
        format=pandoc_format,
        extra_args=args,
    )
    latex_fragment = _unwrap_display_math(latex_fragment)
    latex_fragment = re.sub(
        r'(\\begin\{proof\}[^\n]*)\n(\s*\n)+\\begin\{enumerate\}',
        lambda m: m.group(1) + '\n' + r'\mbox{}\\\vspace{-\topsep}' + '\n' + r'\begin{enumerate}',
        latex_fragment,
    )
    return latex_fragment

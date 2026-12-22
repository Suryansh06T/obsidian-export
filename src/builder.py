import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from src.utils import get_safe_filename, get_safe_label, get_figure_stem, extract_valid_paths
from src.markdown_engine import process_markdown_note, process_inline_text
from src.latex_template import get_preamble

MANIFEST_FILENAME = ".manifest.json"


def _load_manifest(output_dir: Path) -> dict:
    manifest_path = output_dir / MANIFEST_FILENAME
    if manifest_path.exists():
        try:
            return json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_manifest(output_dir: Path, manifest: dict):
    (output_dir / MANIFEST_FILENAME).write_text(
        json.dumps(manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def _get_section_command(depth: int, config: dict) -> str:
    commands = config.get("section_commands", {"0": "\\section", "1": "\\subsection", "2": "\\subsubsection"})
    return commands.get(str(depth), "\\subsubsection")


def _get_theorem_types(config: dict) -> set:
    return set(config.get("theorem_types", [
        "definition", "theorem", "proof", "lemma",
        "corollary", "proposition", "remark", "example",
    ]))


def _get_frontmatter_type(md_file_path: Path) -> str | None:
    if not md_file_path.exists():
        return None
    content = md_file_path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not m:
        return None
    front = m.group(1)
    tm = re.search(r"^type\s*:\s*(\S+)", front, re.MULTILINE)
    return tm.group(1).lower() if tm else None


def _resolve_note_path(vault_path: Path, obsidian_path: str) -> Path | None:
    direct = vault_path / f"{obsidian_path}.md"
    if direct.exists():
        return direct
    for md_file in vault_path.rglob(f"{obsidian_path}.md"):
        return md_file
    return None


def _make_bibliography(config: dict, vault_path: Path) -> str:
    bib_rel = config.get("bibliography")
    if bib_rel:
        bib_path = vault_path / bib_rel
        if bib_path.exists():
            return bib_path.read_text(encoding="utf-8")
        print(f"Warning: bibliography not found at {bib_path}, using placeholder")
    return (
        "@misc{dummy_ref,\n"
        '    title = {Placeholder Reference},\n'
        '    author = {System},\n'
        '    year = {2026}\n'
        "}\n"
    )


def _collect_conversion_tasks(nodes, depth, vault_path, config, figure_settings):
    """Walk the tree and return a flat list of conversion-task dicts for all valid notes."""
    theorem_types = _get_theorem_types(config)
    label_prefix = config.get("label_prefix", "sec:")
    tex_subdir = config.get("tex_subdir", "tex_files")
    tasks = []

    for node in nodes:
        if node.get("type") == "text":
            if node["children"]:
                tasks.extend(
                    _collect_conversion_tasks(node["children"], depth + 1, vault_path, config, figure_settings)
                )
            continue

        obsidian_path = node["path"]
        title = node["title"]
        md_file_path = _resolve_note_path(vault_path, obsidian_path) if obsidian_path else None
        if md_file_path is None:
            if node["children"]:
                tasks.extend(
                    _collect_conversion_tasks(node["children"], depth + 1, vault_path, config, figure_settings)
                )
            continue

        note_type = _get_frontmatter_type(md_file_path)
        is_theorem_note = note_type in theorem_types
        is_proof_note = note_type == "proof"
        alias = title if is_theorem_note else None

        safe_filename = get_safe_filename(title)
        relative_path = f"{tex_subdir}/{safe_filename}"

        figure_config = None
        if figure_settings:
            note_stem = get_figure_stem(obsidian_path)
            figure_config = {**figure_settings, "note_stem": note_stem}

        tasks.append({
            "md_file_path": md_file_path,
            "depth": depth,
            "figure_config": figure_config,
            "alias": alias,
            "is_proof_note": is_proof_note,
            "relative_path": relative_path,
            "source_key": str(md_file_path.resolve()),
            "mtime": md_file_path.stat().st_mtime,
        })

        if node["children"]:
            tasks.extend(
                _collect_conversion_tasks(node["children"], depth + 1, vault_path, config, figure_settings)
            )

    return tasks


def _run_conversions(tasks, vault_path, valid_paths, pandoc_args, pandoc_format,
                     pandoc_output_format, label_prefix, theorem_types_list):
    """Run Pandoc conversions in parallel via ThreadPoolExecutor."""
    def _convert(task):
        content = process_markdown_note(
            task["md_file_path"], vault_path, valid_paths,
            task["depth"], task["figure_config"], alias=task["alias"],
            pandoc_args=pandoc_args, pandoc_format=pandoc_format,
            pandoc_output_format=pandoc_output_format, label_prefix=label_prefix,
            theorem_types=theorem_types_list, is_proof_note=task["is_proof_note"],
        )
        return task["relative_path"], content

    results = {}
    with ThreadPoolExecutor(max_workers=os.cpu_count()) as pool:
        futures = [pool.submit(_convert, t) for t in tasks]
        for future in as_completed(futures):
            rel_path, content = future.result()
            results[rel_path] = content
    return results


def _traverse(nodes, depth, vault_path, valid_paths, main_tex, file_contents,
              figure_settings=None, config=None, parent_is_text=False,
              appendix_emitted=None):
    if config is None:
        config = {}
    if appendix_emitted is None:
        appendix_emitted = [False]
    theorem_types = _get_theorem_types(config)
    label_prefix = config.get("label_prefix", "sec:")
    tex_subdir = config.get("tex_subdir", "tex_files")
    pandoc_args = config.get("pandoc_args", ["--biblatex", "--wrap=none", "--no-highlight"])
    pandoc_format = config.get("pandoc_format", "markdown")
    pandoc_output_format = config.get("pandoc_output_format", "latex")
    theorem_types_list = config.get("theorem_types", [
        "definition", "theorem", "proof", "lemma",
        "corollary", "proposition", "remark", "example",
    ])

    for node in nodes:
        if node.get("type") == "text":
            latex = process_inline_text(
                node["title"], valid_paths, label_prefix,
            )
            prefix = "\\noindent\\hspace*{1em} " if parent_is_text else "\\noindent "
            main_tex.append(prefix + latex)
            if node["children"]:
                _traverse(
                    node["children"], depth + 1, vault_path, valid_paths,
                    main_tex, file_contents, figure_settings, config,
                    parent_is_text=True, appendix_emitted=appendix_emitted,
                )
            continue

        title = node["title"]
        obsidian_path = node["path"]

        md_file_path = _resolve_note_path(vault_path, obsidian_path) if obsidian_path else None

        is_theorem_note = False
        is_proof_note = False
        if md_file_path:
            note_type = _get_frontmatter_type(md_file_path)
            is_theorem_note = note_type in theorem_types
            is_proof_note = note_type == "proof"

        if not appendix_emitted[0] and title.lower().startswith("appendix"):
            main_tex.append("\\appendix")
            appendix_emitted[0] = True

        if is_theorem_note:
            cmd = _get_section_command(depth, config)
            main_tex.append(f"\\addcontentsline{{toc}}{{{cmd.lstrip('\\')}}}{{{title}}}")
        else:
            cmd = _get_section_command(depth, config)
            main_tex.append(f"{cmd}{{{title}}}")

        if md_file_path:
            safe_label = get_safe_label(obsidian_path, label_prefix)
            main_tex.append(f"\\label{{{safe_label}}}")

            safe_filename = get_safe_filename(title)
            relative_path = f"{tex_subdir}/{safe_filename}"

            figure_config = None
            if figure_settings:
                note_stem = get_figure_stem(obsidian_path)
                figure_config = {**figure_settings, "note_stem": note_stem}

            alias = title if is_theorem_note else None
            if relative_path not in file_contents:
                file_contents[relative_path] = process_markdown_note(
                    md_file_path, vault_path, valid_paths, depth, figure_config, alias=alias,
                    pandoc_args=pandoc_args, pandoc_format=pandoc_format,
                    pandoc_output_format=pandoc_output_format, label_prefix=label_prefix,
                    theorem_types=theorem_types_list, is_proof_note=is_proof_note,
                )
            main_tex.append(f"\\input{{{relative_path}}}")
        elif obsidian_path:
            safe_filename = get_safe_filename(title)
            relative_path = f"{tex_subdir}/{safe_filename}"
            file_contents[relative_path] = (
                f"% Error: Source note not found at {obsidian_path}.md"
            )
            main_tex.append(f"\\input{{{relative_path}}}")

        if node["children"]:
            _traverse(
                node["children"], depth + 1, vault_path, valid_paths,
                main_tex, file_contents, figure_settings, config,
                appendix_emitted=appendix_emitted,
            )


def generate_latex_content(
    tree: list,
    vault_path: Path,
    preamble_path: str = None,
    output_dir: Path = None,
    config: dict = None,
    doc_title: str = "",
) -> dict:
    file_contents = {}
    main_tex = get_preamble(preamble_path, config, doc_title)
    valid_paths = extract_valid_paths(tree)

    figure_settings = None
    if config and config.get("figures_dir"):
        figure_settings = {
            "output_dir": str(output_dir),
            "figures_dir": config["figures_dir"],
            "mpl_preamble": config.get("mpl_preamble", ""),
            "mpl_postamble": config.get("mpl_postamble", ""),
            "latex_compiler": config.get("latex_compiler", "pdflatex"),
        }

    tasks = _collect_conversion_tasks(tree, 0, vault_path, config, figure_settings)

    manifest = _load_manifest(output_dir) if output_dir else {}
    pending = []
    for task in tasks:
        entry = manifest.get(task["source_key"])
        if entry and entry["mtime"] == task["mtime"]:
            cached_path = output_dir / task["relative_path"]
            if cached_path.exists():
                file_contents[task["relative_path"]] = cached_path.read_text(encoding="utf-8")
                continue
        pending.append(task)

    if pending:
        pandoc_args = config.get("pandoc_args", ["--biblatex", "--wrap=none", "--no-highlight"])
        pandoc_format = config.get("pandoc_format", "markdown")
        pandoc_output_format = config.get("pandoc_output_format", "latex")
        label_prefix = config.get("label_prefix", "sec:")
        theorem_types_list = config.get("theorem_types", [
            "definition", "theorem", "proof", "lemma",
            "corollary", "proposition", "remark", "example",
        ])
        converted = _run_conversions(
            pending, vault_path, valid_paths,
            pandoc_args, pandoc_format, pandoc_output_format,
            label_prefix, theorem_types_list,
        )
        file_contents.update(converted)

    if output_dir:
        _save_manifest(output_dir, {t["source_key"]: {"mtime": t["mtime"], "relative_path": t["relative_path"]} for t in tasks})

    _traverse(tree, 0, vault_path, valid_paths, main_tex, file_contents, figure_settings, config,
              appendix_emitted=[False])

    before_bibliography = config.get("before_bibliography", "") if config else ""
    if before_bibliography:
        main_tex.append(before_bibliography)
    main_tex.append("\\printbibliography")
    main_tex.append("\\end{document}")

    file_contents["main.tex"] = "\n".join(main_tex)
    file_contents["references.bib"] = _make_bibliography(config, vault_path)

    return file_contents

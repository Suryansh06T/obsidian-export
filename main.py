import subprocess
import time
from pathlib import Path

from src.config import load_config
from src.toc_parser import parse_obsidian_toc
from src.builder import generate_latex_content
from src.compiler import compile_pdf


def _resolve_toc_path(config: dict) -> Path:
    return Path(config["vault_path"]) / config["toc_path"]


def _setup_output_directory(output_dir: str) -> Path:
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    (path / "tex_files").mkdir(exist_ok=True)
    (path / "build").mkdir(exist_ok=True)
    for stale in ("main.tex", "references.bib"):
        (path / stale).unlink(missing_ok=True)
    return path


def _write_project_to_disk(file_contents: dict, output_dir: Path):
    for relative_path, content in file_contents.items():
        full_path = output_dir / relative_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)


def _open_viewer(pdf_path: Path, viewer_cmd: str) -> subprocess.Popen | None:
    if not pdf_path.exists():
        print(f"Warning: PDF not found at {pdf_path}, cannot open viewer")
        return None
    try:
        proc = subprocess.Popen(
            [viewer_cmd, str(pdf_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"Opened viewer: {viewer_cmd} {pdf_path}")
        return proc
    except FileNotFoundError:
        print(f"Warning: viewer '{viewer_cmd}' not found. Install it or set --viewer.")
        return None


def _collect_toc_source_paths(tree: list, vault_path: Path) -> list[Path]:
    paths = []
    for node in tree:
        if node.get("path"):
            resolved = vault_path / f"{node['path']}.md"
            if resolved.exists():
                paths.append(resolved)
        if node.get("children"):
            paths.extend(_collect_toc_source_paths(node["children"], vault_path))
    return paths


def _run_pipeline(config: dict, output_dir: Path) -> tuple:
    toc_file = _resolve_toc_path(config)
    raw_toc = toc_file.read_text(encoding="utf-8")
    parsed_tree, frontmatter = parse_obsidian_toc(raw_toc)
    latex_files = generate_latex_content(
        parsed_tree,
        Path(config["vault_path"]),
        config.get("preamble_template"),
        output_dir,
        config,
        doc_title=frontmatter.get("title", ""),
    )
    _write_project_to_disk(latex_files, output_dir)
    compile_pdf(output_dir, config)
    return parsed_tree, frontmatter


def _run_watch_loop(config: dict, output_dir: Path, parsed_tree: list):
    vault_path = Path(config["vault_path"])
    viewer_cmd = config.get("viewer", "zathura")
    poll_interval = config.get("poll_interval", 2)
    pdf_path = output_dir / config.get("output_subdir", "build") / "main.pdf"

    viewer_proc = _open_viewer(pdf_path, viewer_cmd)

    source_paths = _collect_toc_source_paths(parsed_tree, vault_path)
    toc_path = _resolve_toc_path(config)
    source_paths.append(toc_path)
    mtimes = {p: p.stat().st_mtime for p in source_paths}

    print(
        f"\nWatch mode active — polling {len(source_paths)} file(s) every {poll_interval}s"
    )
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            time.sleep(poll_interval)
            changed = False
            for path in source_paths:
                if not path.exists():
                    continue
                current_mtime = path.stat().st_mtime
                if current_mtime != mtimes.get(path):
                    print(f"Change detected: {path.name}")
                    mtimes[path] = current_mtime
                    changed = True

            if changed:
                print("\nRecompiling...")
                source_paths.clear()
                source_paths.extend(
                    _collect_toc_source_paths(
                        _run_pipeline(config, output_dir)[0], vault_path
                    )
                )
                source_paths.append(toc_path)
                mtimes.clear()
                mtimes.update({p: p.stat().st_mtime for p in source_paths})
                print("Done.\n")
    except KeyboardInterrupt:
        print("\nWatch mode terminated by user.")
    finally:
        if viewer_proc and viewer_proc.poll() is None:
            viewer_proc.terminate()
            viewer_proc.wait(timeout=3)


def main():
    config = load_config()

    toc_file = _resolve_toc_path(config)
    if not toc_file.exists():
        print(f"Error: TOC file not found at {toc_file}")
        return

    output_dir = _setup_output_directory(config["output_dir"])

    print(f"Reading TOC from: {toc_file}")

    parsed_tree, frontmatter = _run_pipeline(config, output_dir)

    if config.get("watch"):
        _run_watch_loop(config, output_dir, parsed_tree)


if __name__ == "__main__":
    import sys

    if "--watch" not in sys.argv:
        sys.argv.insert(1, "--watch")
    main()

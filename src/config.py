import argparse
import json
from pathlib import Path


DEFAULT_CONFIG_PATH = "obsidian_export_config.json"

_DEFAULTS = {
    "output_dir": "latex_build",
    "bibliography": "references.bib",
    "compiler": "latexmk",
    "latex_compiler": "pdflatex",
    "document_class": "article",
    "fontsize": "11pt",
    "papersize": "a4paper",
    "font": "tgschola",
    "margin": "1in",
    "citation_style": "numeric",
    "section_commands": {
        "0": "\\section",
        "1": "\\subsection",
        "2": "\\subsubsection",
    },
    "theorem_types": [
        "definition", "theorem", "proof", "lemma",
        "corollary", "proposition", "remark", "example",
    ],
    "label_prefix": "sec:",
    "tex_subdir": "tex_files",
    "pandoc_args": ["--biblatex", "--wrap=none", "--no-highlight"],
    "pandoc_format": "markdown",
    "pandoc_output_format": "latex",
    "compiler_args": ["-pdf", "-interaction=nonstopmode"],
    "output_subdir": "build",
    "preamble_extra": "",
    "before_bibliography": "",
    "watch": False,
    "viewer": "zathura",
    "poll_interval": 2,
}


def _merge_config(file_config: dict, cli_overrides: dict) -> dict:
    config = dict(file_config)
    for key, value in cli_overrides.items():
        if value is not None:
            config[key] = value
    return config


def load_config() -> dict:
    parser = argparse.ArgumentParser(
        description="Export an Obsidian vault to a LaTeX PDF document."
    )
    parser.add_argument("--config", default=DEFAULT_CONFIG_PATH, help="Path to config file")
    parser.add_argument("--vault-path", help="Root directory of the Obsidian vault")
    parser.add_argument("--toc-path", help="Relative path of the TOC note within the vault")
    parser.add_argument("--output-dir", help="Directory for the LaTeX build output")
    parser.add_argument("--preamble-template", help="Path to the LaTeX preamble template")
    parser.add_argument("--bibliography", help="Path to the bibliography file")
    parser.add_argument("--compiler", help="LaTeX compiler executable for the main document")
    parser.add_argument("--figures-dir", help="Subdirectory for generated figures")
    parser.add_argument("--latex-compiler", help="LaTeX compiler for standalone figure compilation")
    parser.add_argument("--mpl-preamble", help="Python preamble code for matplotlib figures")
    parser.add_argument("--mpl-postamble", help="Python postamble code for matplotlib figures")
    parser.add_argument("--watch", action="store_true", default=None, help="Watch TOC-referenced files and auto-recompile on change")
    parser.add_argument("--viewer", help="PDF viewer command (default: zathura)")
    parser.add_argument("--poll-interval", type=int, help="Seconds between file-change polls in watch mode (default: 2)")

    parsed = parser.parse_args()

    file_config = {}
    config_path = Path(parsed.config)
    if config_path.exists():
        with open(config_path) as f:
            file_config = json.load(f)

    cli_overrides = {
        "vault_path": parsed.vault_path,
        "toc_path": parsed.toc_path,
        "output_dir": parsed.output_dir,
        "preamble_template": parsed.preamble_template,
        "bibliography": parsed.bibliography,
        "compiler": parsed.compiler,
        "figures_dir": parsed.figures_dir,
        "latex_compiler": parsed.latex_compiler,
        "mpl_preamble": parsed.mpl_preamble,
        "mpl_postamble": parsed.mpl_postamble,
        "watch": parsed.watch,
        "viewer": parsed.viewer,
        "poll_interval": parsed.poll_interval,
    }

    config = _merge_config(file_config, cli_overrides)

    for key, value in _DEFAULTS.items():
        config.setdefault(key, value)

    preamble_default = str(Path(__file__).parent / "template" / "preamble.tex")
    config.setdefault("preamble_template", preamble_default)

    missing = [k for k in ("vault_path", "toc_path") if k not in config]
    if missing:
        parser.error(f"Missing required config: {', '.join(missing)}")

    return config

# obsidian-export

**Compile a hierarchy of Obsidian notes into one typeset LaTeX/PDF document.**

`obsidian-export` reads a Table of Contents (TOC) note from an Obsidian vault, walks its links in order, converts each Markdown note to LaTeX with Pandoc, and compiles the whole project with `latexmk`. It is aimed at mathematical and scientific vaults: theorem-like headings become proper LaTeX environments, `[[wikilinks]]` become internal hyperlinks, and embedded figures can be written as Matplotlib or LaTeX code blocks.

## Features

- **TOC-driven builds** — one Markdown note defines the document structure. Headings become structural nodes, nested bullets become sections/subsections, and plain-text lines become unnumbered text nodes.
- **Theorem environments** — headings such as `## Definition`, `## Theorem`, `## Lemma`, `## Corollary`, `## Proposition`, `## Remark`, `## Example`, and `## Proof` are wrapped in numbered LaTeX environments. The list is configurable (`theorem_types`).
- **Proof notes** — notes with `type: proof` in their frontmatter can use `# To Prove` and `# Proof` sections; the exporter wires up the proof heading and links it back to the referenced result.
- **Wikilinks** — `[[path/to/note|Alias]]` links to notes in the TOC become `\hyperref` internal links. Unknown targets fall back to their alias text.
- **Figures from code** — fenced `mpl` and `latex` blocks under headings like `## Figure` or `## Plot` are executed to produce PDF figures and included with captions. Matplotlib blocks honour a configurable preamble/postamble (for shared styles and output paths).
- **Image embeds** — `![[path/to/image.png]]` embeds are copied into the build's figures directory and turned into figure environments, with an optional caption.
- **Algorithm blocks** — fenced LaTeX `algorithm` environments are promoted to `[H]` float placement.
- **Bibliography & citations** — reads a `.bib` file from the vault (or falls back to a placeholder) and uses `biblatex` for citations.
- **Watch mode** — after building, the exporter can open the PDF and watch the TOC and referenced notes, recompiling when a file changes.
- **Configurable** — JSON config file plus CLI overrides for vault, TOC, output, preamble, typography, section commands, figure settings, viewer, and poll interval.

## Requirements

- Python 3.10+
- [Pandoc](https://pandoc.org/) available on `PATH`
- A LaTeX distribution with `latexmk` and `pdflatex` (TeX Live or MiKTeX)
- LaTeX packages used by the default preamble: `amsmath`, `amssymb`, `amsthm`, `mathtools`, `mathpazo`, `booktabs`, `xcolor`, `hyperref`, `braket`, `algorithm`, `algpseudocode`, `caption`, `biblatex`, `geometry`
- A PDF viewer for watch mode (default: `zathura`; override with `--viewer`)

Install the Python dependency:

```bash
pip install -r requirements.txt
```

## Quick start

1. Clone the repository:

   ```bash
   git clone https://github.com/Suryansh06T/obsidian-export.git
   cd obsidian-export
   ```

2. Copy the example config and point it at your vault:

   ```bash
   cp obsidian_export_config.example.json obsidian_export_config.json
   $EDITOR obsidian_export_config.json
   ```

   `vault_path` must be an absolute path (for example `/home/you/Obsidian`). `toc_path` is relative to the vault.

3. Build:

   ```bash
   python3 main.py
   ```

   The generated LaTeX project is written to `output_dir` (`latex_build/` by default):

   ```text
   latex_build/
   ├── main.tex
   ├── references.bib
   ├── tex_files/      # one .tex fragment per note
   ├── figures/        # generated/copied figures
   └── build/main.pdf  # compiled PDF
   ```

   At this revision `main.py` enables watch mode from its `__main__` block: it builds once, opens the PDF in the configured viewer, and recompiles when a referenced note changes. Stop it with `Ctrl+C`. Use `--viewer xdg-open` or another command if you do not have Zathura.

Configuration can also be overridden on the command line, for example:

```bash
python3 main.py --config my_config.json --vault-path /path/to/vault \
  --toc-path "Index.md" --output-dir latex_build --viewer xdg-open --poll-interval 2
```

## TOC format

The TOC is a regular Obsidian note. Headings and nested list items define the structure; each list item points at a note with a wikilink:

```markdown
---
title: My Report
---

# Part 1 — Foundations

- [[Notes/definitions|Definitions]]
  - [[Notes/axioms|Axioms]]
- [[Notes/theorems|Theorems]]

## Part 2 — Applications

1. [[Applications/problem-1|Problem 1]]
2. [[Applications/problem-2|Problem 2]]
```

- `#` / `##` headings create a section node; the heading text is used as the title.
- List items (`-`, `*`, `1.`) create linked nodes. Indentation nests them; the alias after `|` becomes the title (otherwise the last path segment).
- Other non-empty lines become plain text nodes.

## Note conventions

### Theorem-like headings

Inside a note, use a Markdown heading whose text starts with one of the theorem keywords:

```markdown
## Definition (Entropy)

...

## Theorem

...

## Proof
...
```

The exporter replaces these sections with `\begin{definition}...\end{definition}`, `\begin{theorem}...`, etc. The configured `theorem_types` default to `definition`, `theorem`, `proof`, `lemma`, `corollary`, `proposition`, `remark`, and `example`. Notes whose frontmatter has `type: <theorem_type>` get a linked alias in the heading.

For proof notes (`type: proof`), use:

```markdown
# To Prove

[[Notes/theorem-to-prove|Statement]]

# Proof

...
```

### Figures from code

Put an `mpl` or `latex` fenced block under a heading named `Figure`, `Diagram`, `Circuit`, `Truth Table`, `Plot`, or `Graph`:

````markdown
## Plot — Damped oscillation

```mpl
t = np.linspace(0, 10, 400)
plt.plot(t, np.exp(-0.3 * t) * np.cos(3 * t))
```

Caption text after the code block (or before it) becomes the figure caption.
````

- `mpl` blocks are run with Python (using the `obsidian` conda environment if available, otherwise the current interpreter) and the generated PDF is saved through `$OBSIDIAN_OUTFILE`. Configure shared imports/style via `mpl_preamble`, and saving via `mpl_postamble`.
- `latex` blocks are compiled with `latex_compiler` (default `pdflatex`) and wrapped in a `standalone` document if they do not already have a `\documentclass`.
- Both produce `figures/<note>_figN.pdf`, included as captioned `figure` environments.

### Image embeds

```markdown
![[assets/diagram.png]]

Optional caption text on the following line.
```

Images are copied into `figures/` and wrapped in a `figure` environment.

## Configuration reference

`obsidian_export_config.json` (see `obsidian_export_config.example.json`):

| Key | Default | Meaning |
| --- | --- | --- |
| `vault_path` | — (required) | Absolute path to the Obsidian vault |
| `toc_path` | — (required) | Path of the TOC note relative to the vault |
| `output_dir` | `latex_build` | Directory for generated LaTeX and the PDF |
| `preamble_template` | `src/template/preamble.tex` | LaTeX preamble template |
| `bibliography` | `references.bib` | `.bib` file path relative to the vault |
| `figures_dir` | `figures` | Subdirectory of `output_dir` for figures (enable figure processing by setting it) |
| `compiler` | `latexmk` | LaTeX build driver |
| `latex_compiler` | `pdflatex` | Compiler for `latex` figure blocks |
| `mpl_preamble` / `mpl_postamble` | — | Python code prepended/appended to `mpl` blocks |
| `document_class` | `article` | LaTeX document class |
| `fontsize` | `11pt` | Font size |
| `papersize` | `a4paper` | Paper size |
| `font` | `tgschola` | `mathpazo`/font package used by the preamble |
| `margin` | `1in` | Page margin |
| `citation_style` | `numeric` | `biblatex` style |
| `section_commands` | `{"0": "\\section", ...}` | Depth → LaTeX section command |
| `theorem_types` | list above | Headings treated as theorem environments |
| `label_prefix` | `sec:` | Prefix for generated `\label`s |
| `tex_subdir` | `tex_files` | Subdirectory of `output_dir` for per-note fragments |
| `output_subdir` | `build` | Subdirectory of `output_dir` for compiler output (`build/main.pdf`) |
| `preamble_extra` / `before_bibliography` | `""` | Raw LaTeX injected into the preamble / before the bibliography |
| `viewer` | `zathura` | PDF viewer command for watch mode |
| `poll_interval` | `2` | Seconds between watch-mode polls |
| `watch` | `false` | Enabled from the `__main__` entry point |

## Project layout

| Path | Purpose |
| --- | --- |
| `main.py` | Entry point, build orchestration, output setup, watch loop |
| `src/config.py` | JSON config loader and CLI arguments |
| `src/toc_parser.py` | Parses the TOC note into a tree |
| `src/builder.py` | Builds `main.tex` and per-note fragments, handles parallel conversion and manifests |
| `src/markdown_engine.py` | Wikilinks, theorem environments, proofs, algorithms, images, figure blocks |
| `src/figure_engine.py` | Runs `mpl` / `latex` figure blocks and emits `figure` environments |
| `src/compiler.py` | Runs `latexmk` and reports errors |
| `src/latex_template.py` + `src/template/preamble.tex` | LaTeX preamble template and rendering |
| `src/utils.py` | Filename/label helpers and path extraction |

## Limitations

- Wikilinks resolve only to notes that appear in the TOC tree; other links render as plain alias text.
- `mpl` figure blocks prefer the `obsidian` conda environment when available, falling back to the current Python interpreter.
- The PDF is compiled with the configured `latex_compiler`/`latexmk`; errors are summarised from the LaTeX log.

## License

MIT — see [LICENSE](LICENSE).

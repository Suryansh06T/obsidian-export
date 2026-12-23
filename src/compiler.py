import os
import subprocess
from pathlib import Path


def compile_pdf(base_dir: Path, config: dict = None):
    if config is None:
        config = {}
    compiler = config.get("compiler", "latexmk")
    compiler_args = config.get("compiler_args", [
        "-pdf", "-interaction=nonstopmode",
        "-e", "$max_repeat=3",
    ])
    output_subdir = config.get("output_subdir", "build")

    build_dir = base_dir / output_subdir
    build_dir.mkdir(exist_ok=True)
    log_path = build_dir / "main.log"

    print(f"Compiling LaTeX to PDF in {build_dir.absolute()}...")
    try:
        subprocess.run(
            [compiler] + compiler_args + [f"-outdir={build_dir.name}", "main.tex"],
            cwd=base_dir,
            check=True,
            capture_output=True,
            text=True,
        )
        target_pdf = build_dir / "main.pdf"
        print(f"Compilation successful: {target_pdf}")
    except subprocess.CalledProcessError:
        print("\n--- LaTeX Compilation Failed ---")
        if log_path.exists():
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            print("Detected Errors:")
            for i, line in enumerate(lines):
                if line.startswith("!"):
                    context = "".join(lines[i : i + 3]).strip()
                    print(f"\n{context}")
        else:
            print("Log file not found. Compilation failed before starting.")
        print(f"\nFor full details, check: {log_path}")
    except FileNotFoundError:
        print(f"Error: '{compiler}' command not found.")

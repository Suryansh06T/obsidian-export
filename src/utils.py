def get_safe_filename(title: str) -> str:
    sanitised = [c for c in title if c.isalpha() or c.isdigit()]
    return "".join(sanitised).lower() + ".tex"


def get_safe_label(path: str, prefix: str = "sec:") -> str:
    sanitised = [c for c in path if c.isalnum()]
    return prefix + "".join(sanitised).lower()


def get_figure_stem(obsidian_path: str) -> str:
    stem = obsidian_path.replace("/", "_").replace(" ", "_")
    return "".join(c for c in stem if c.isalnum() or c in "_-").lower()


def extract_valid_paths(tree: list) -> set:
    paths = set()

    def recurse(nodes):
        for node in nodes:
            if node["path"]:
                paths.add(node["path"])
            recurse(node["children"])

    recurse(tree)
    return paths

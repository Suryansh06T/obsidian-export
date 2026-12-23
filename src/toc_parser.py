import re


def extract_frontmatter(raw_text: str) -> tuple[dict, list[str]]:
    """Extract YAML frontmatter as a dict, returning (frontmatter, remaining_lines)."""
    lines = raw_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, lines

    try:
        end_idx = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration:
        return {}, lines

    front_block = lines[1:end_idx]
    rest = lines[end_idx + 1:]

    frontmatter = {}
    for line in front_block:
        m = re.match(r"^\s*(\S+)\s*:\s*(.*?)\s*$", line)
        if m:
            key = m.group(1)
            value = m.group(2).strip("\"'")
            frontmatter[key] = value

    return frontmatter, rest


def strip_frontmatter(lines: list[str]) -> list[str]:
    """Removes YAML frontmatter blocks from the beginning of the text."""
    if not lines or lines[0].strip() != "---":
        return lines

    try:
        end_idx = lines.index("---", 1)
        return lines[end_idx + 1 :]
    except ValueError:
        return lines  # Malformed frontmatter, return unmodified


def extract_link_data(content: str) -> tuple[str | None, str]:
    """Extracts Obsidian wikilink path and alias. Returns (path, title)."""
    link_match = re.search(r"\[\[(.*?)\]\]", content)

    if not link_match:
        return None, content.strip()

    link_content = link_match.group(1)
    if "|" in link_content:
        path, title = link_content.split("|", 1)
    else:
        path = link_content
        title = link_content.split("/")[-1]  # Fallback to filename

    return path, title.strip()


def parse_obsidian_toc(raw_text: str) -> tuple[list[dict], dict]:
    """Builds a hierarchical tree from an Obsidian TOC note.

    Returns (tree, frontmatter) where frontmatter is the parsed YAML frontmatter dict.
    """
    frontmatter, lines = extract_frontmatter(raw_text)
    lines = [line for line in lines if line.strip()]

    tree = []
    stack = []

    for line in lines:
        if line.startswith("#"):
            title = line.lstrip("#").strip()
            node = {"title": title, "path": None, "children": []}
            tree.append(node)
            stack = [{"node": node, "indent": -1}]
            continue

        list_match = re.match(r"^(\s*)(?:\d+\.|\-|\*)\s+(.*)", line)
        if list_match:
            indent_level = len(list_match.group(1).expandtabs(4))
            content = list_match.group(2)

            path, title = extract_link_data(content)
            node = {"title": title, "path": path, "children": []}

            while stack and stack[-1]["indent"] >= indent_level:
                stack.pop()

            if stack:
                stack[-1]["node"]["children"].append(node)
            else:
                tree.append(node)

            stack.append({"node": node, "indent": indent_level})
        else:
            stripped = line.strip()
            if not stripped:
                continue
            expanded = line.expandtabs(4)
            raw_indent = len(expanded) - len(expanded.lstrip())
            indent_level = raw_indent // 4 * 4

            node = {
                "title": stripped,
                "path": None,
                "children": [],
                "type": "text",
            }

            while stack and stack[-1]["indent"] >= indent_level:
                stack.pop()

            if stack:
                stack[-1]["node"]["children"].append(node)
            else:
                tree.append(node)

            stack.append({"node": node, "indent": indent_level})

    return tree, frontmatter

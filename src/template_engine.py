import re


def render_template(text: str, variables: dict) -> str:
    def replacer(m):
        expr = m.group(1).strip()
        default = None
        if "|" in expr:
            expr, default = expr.split("|", 1)
        value = variables.get(expr, default)
        return str(value) if value is not None else m.group(0)
    return re.sub(r"\{\{([^}{]+)\}\}", replacer, text)

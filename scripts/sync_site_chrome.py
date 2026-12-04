"""Keep public navigation and footer identical, including static/no-JavaScript pages."""

import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "src/somafold/site"


def render_chrome(content, route):
    for part in ("header", "footer"):
        fragment = (SITE / "partials" / f"{part}.html").read_text().strip()
        if part == "header":
            fragment = re.sub(
                r"<nav[\s\S]*?</nav>",
                lambda m: m[0].replace(f'href="{route}"', f'href="{route}" aria-current="page"'),
                fragment,
            )
        content = re.sub(
            rf"<!-- site-{part}:start -->[\s\S]*?<!-- site-{part}:end -->",
            f"<!-- site-{part}:start -->\n{fragment}\n<!-- site-{part}:end -->",
            content,
        )
    return content


if __name__ == "__main__":
    for name in ("index", "validation", "compatibility", "demo", "guide"):
        path = SITE / f"{name}.html"
        path.write_text(render_chrome(path.read_text(), "/" if name == "index" else f"/{name}"))

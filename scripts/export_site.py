"""Export the public site only; never copy workspace data, credentials or private code."""

import argparse
import shutil
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, default=ROOT / "dist/site")
parser.add_argument("--app-url", default="./guide.html")
args = parser.parse_args()
if (args.app_url != "./guide.html" and urlparse(args.app_url).scheme not in {"http", "https"}) or any(
    c in args.app_url for c in '"<>'
):
    parser.error("app-url must be an HTTP(S) URL or ./guide.html")
out = args.output
out.mkdir(parents=True, exist_ok=True)
site = ROOT / "src/somafold/site"
web = ROOT / "src/somafold/web"
(out / "assets").mkdir(exist_ok=True)
shutil.copytree(web / "fonts", out / "assets/fonts", dirs_exist_ok=True)
shutil.copyfile(web / "mark.svg", out / "assets/mark.svg")
shutil.copyfile(web / "charts.js", out / "assets/charts.js")
for asset in ("journey.js", "journey-model.js", "journey.css"):
    shutil.copyfile(web / asset, out / "assets" / asset)
(out / "assets/style.css").write_text((web / "style.css").read_text().replace("/assets/", "./"))
(out / "site-assets").mkdir(exist_ok=True)
for name in (
    "site.css",
    "site.js",
    "config.json",
    "demo.css",
    "demo.js",
    "demo-data.json",
    "validation.js",
    "validation-data.json",
):
    content = (
        (site / name).read_text().replace("/assets/", "../assets/").replace("/site-assets/", "./site-assets/")
    )
    if name == "site.js":
        content = content.replace('"/compatibility"', '"./compatibility.html"').replace(
            '"/validation#evidence"', '"./validation.html#evidence"'
        )
    (out / "site-assets" / name).write_text(content)
shutil.copytree(site / "logos", out / "site-assets/logos", dirs_exist_ok=True)
for name in ("index.html", "guide.html", "demo.html", "validation.html", "compatibility.html"):
    content = (
        (site / name).read_text().replace("/assets/", "./assets/").replace("/site-assets/", "./site-assets/")
    )
    content = (
        content.replace('href="/workspace"', f'href="{args.app_url}"')
        .replace('href="/guide', 'href="./guide.html')
        .replace('href="/validation', 'href="./validation.html')
        .replace('href="/compatibility', 'href="./compatibility.html')
        .replace('href="/demo', 'href="./demo.html')
        .replace('href="/"', 'href="./index.html"')
    )
    if args.app_url == "./guide.html":
        content = content.replace("Open workspace", "Get started")
        content = content.replace("Start with your own records", "Set up your workspace")
    (out / name).write_text(content)
(out / ".nojekyll").touch()
print(f"Public site exported to {out}; workspace target: {args.app_url}")

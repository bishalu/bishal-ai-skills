"""Puts one finished article into a checkout of bishal.ai. It changes files there and refreshes what Moksha knows. It never commits, pushes or deploys."""
import argparse
import datetime
import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import render
import rules
import steps
from state import SKILL, read, say

CODE = {".py", ".js", ".mjs", ".ts", ".sh", ".json", ".toml", ".yml", ".yaml", ".md"}     # served as text, so that it opens in the browser and the site's own checks leave it alone
OPENING = re.compile(r"# (.+)\n\n\*(.+)\*\n\n")
INDEX = "scripts/moksha/build-index.mjs"


def article(path):
    """A draft and its folder. The first article was written before this skill, so nothing here needs a run record."""
    return SimpleNamespace(name=path.parent.name, dir=path.parent, own=path.parent / ".run", text=lambda name: read(path if name == "draft.md" else path.parent / name))


def links(text):
    """[(the whole link, its address)] for everything but figures and other sites."""
    return [(m[0], m[1]) for m in re.finditer(r"(?<!!)\[[^\]]*\]\(([^)]*)\)", text) if not re.match(r"https?:|mailto:|#", m[1])]


def wrong(run, text, private):
    """Why this can't be published yet."""
    if not OPENING.match(text):
        return ["it should open with # the title, and then one line in *italics* that says what the article is about"]
    found = rules.finished(text, run.dir, private)
    if (run.own / "source").is_file():
        step, owed = steps.where(run)
        found += [f"step {step}: {o}" for o in owed]
    for whole, address in links(text):
        line = text[:text.index(whole)].count("\n") + 1
        if not (run.dir / address).is_file():
            found.append(f"line {line}: {whole} goes nowhere. Give it an address, or the path of a file in {run.dir.name}/")
        elif gone := rules.leaked(read(run.dir / address), private):
            found += [f"{address}: {g}" for g in gone]
    return found


def built(run, text, options, old):
    """{path in the site: what it should hold}"""
    opening, slug = OPENING.match(text), options.slug
    title, line = (re.sub(r"(?<=\w)'(?=\w)", "’", o.strip()) for o in opening.groups())     # the site curls the ones in the text itself
    post, public, body = f"src/content/blog/{slug}", f"public/blog/{slug}", text[opening.end():]
    files = {"src/lib/figures/kit.js": (SKILL / "engine" / "kit.js").read_bytes(), "src/lib/figures/figures.css": (SKILL / "engine" / "figures.css").read_bytes()}
    for whole, address in links(text):
        name = Path(address).name + (".txt" if Path(address).suffix in CODE else "")
        files[f"{public}/{name}"] = (run.dir / address).read_bytes()
        body = body.replace(whole, whole.replace(f"]({address})", f"](../../../../{public}/{name})"))
    for path in render.drawings(run):
        made = "side" if path.stem == "side" else "figure"
        files[f"{post}/images/{path.name}"] = f"import {{ {made} }} from '@/lib/figures/kit.js'\n\n{render.MADE.sub('export default ', read(path), count=1)}".encode()
    beside = re.search(r"until:\s*(\d+)", read(run.dir / "images" / "side.js"))
    date = options.date or (re.search(r"^date: (\S+)$", old, re.M) or [0, datetime.date.today().isoformat()])[1]
    front = [f"title: {json.dumps(title, ensure_ascii=False)}", f"description: {json.dumps(line, ensure_ascii=False)}", f"date: {date}", f"shortName: {json.dumps(options.name, ensure_ascii=False)}"]
    files[f"{post}/index.md"] = "\n".join(["---", *front, *([f"beside: {beside[1]}"] if beside else []), "---", "", body.strip(), ""]).encode()
    files[f"{post}/cover.svg"] = (render.cover(run, options.cover) + "\n").encode()
    return title, files


def main(args):
    ask = argparse.ArgumentParser(prog="check.py publish", description=__doc__, epilog='check.py publish ../next-level-skills/draft.md --slug enforce-skill-rules --name "Enforcing skill rules" --cover sign --site ~/site')
    ask.add_argument("draft", type=Path, help="the article's Markdown file, in its own folder with images/")
    ask.add_argument("--slug", required=True, help="its address, bishal.ai/blog/SLUG, which stays once it is live")
    ask.add_argument("--name", required=True, help="the title in 28 letters at most, for Moksha's button")
    ask.add_argument("--cover", required=True, help="the figure that stands for the article, by the name of its file: the one the opening scene is about, if there is one")
    ask.add_argument("--site", type=Path, required=True, help="a checkout of the site")
    ask.add_argument("--date", type=lambda d: datetime.date.fromisoformat(d).isoformat(), help="YYYY-MM-DD. Without it, the date it already has, or today")
    ask.add_argument("--keys", type=Path, help="the environment file with the Bedrock keys, which only the site's index command reads. SITE/.env unless given")
    options = ask.parse_args(args)
    draft, site = options.draft.expanduser().resolve(), options.site.expanduser().resolve()
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", options.slug):
        raise SystemExit("--slug is lower case words with hyphens")
    if not 0 < len(options.name) <= 28:
        raise SystemExit(f"--name is {len(options.name)} letters, and Moksha's button has room for 28")
    if not (site / INDEX).is_file():
        raise SystemExit(f"{site} is not a checkout of the site: it has no {INDEX}")
    if not draft.is_file():
        raise SystemExit(f"no article at {draft}")
    run = article(draft)
    text = run.text("draft.md")
    if not (run.dir / "images" / f"{options.cover}.js").is_file():
        raise SystemExit(f"--cover: there is no images/{options.cover}.js")
    found = wrong(run, text, steps.private(run))
    if opening := OPENING.match(text):
        heading = f"\ntitle: {json.dumps(opening[1].strip(), ensure_ascii=False)}\n"
        found += [f"it is already in the site as /blog/{p.parent.name}: publish with --slug {p.parent.name}, or delete that article's folders there first"
                  for p in sorted((site / "src/content/blog").glob("*/index.md")) if p.parent.name != options.slug and heading in read(p)]
    if not found:
        page = render.preview(run).as_uri()
        with render.tempfile.TemporaryDirectory() as profile:
            found = render.broken(page, profile)
    if found:
        raise SystemExit("NOT PUBLISHED, and nothing in the site has changed:\n- " + "\n- ".join(found))

    post, share = site / "src/content/blog" / options.slug, f"public/blog/{options.slug}/share.png"
    before = {p: (site / p).read_bytes() for p in (f"src/content/blog/{options.slug}/{n}" for n in ("index.md", "cover.svg")) if (site / p).is_file()}
    old = before.get(f"src/content/blog/{options.slug}/index.md", b"").decode()
    title, files = built(run, text, options, old)
    drawing = files[f"src/content/blog/{options.slug}/cover.svg"]
    # Two pictures of the same page can differ in a few bytes, so it is only taken again when something on it changed.
    if not (site / share).is_file() or before.get(f"src/content/blog/{options.slug}/cover.svg") != drawing or f"title: {json.dumps(title, ensure_ascii=False)}\n" not in old:
        files[share] = render.card(title, drawing.decode())
    changed = [p for p, data in files.items() if not (site / p).is_file() or (site / p).read_bytes() != data]
    for p in changed:
        (site / p).parent.mkdir(parents=True, exist_ok=True)
        (site / p).write_bytes(files[p])
    left = [p for p in (post / "images").glob("*") if f"src/content/blog/{options.slug}/images/{p.name}" not in files]
    left += [p for p in (site / "public/blog" / options.slug).glob("*") if f"public/blog/{options.slug}/{p.name}" not in {*files, share}]

    keys = (options.keys or site / ".env").expanduser()
    index = subprocess.run(["node", *([f"--env-file={keys}"] if keys.is_file() else []), INDEX], cwd=site, capture_output=True, text=True, check=False)
    if index.returncode:
        raise SystemExit(f"The article is in {site}, but Moksha does not know it yet, and the site won't build until it does.\n{index.stderr.strip()[-600:]}\n"
                         + ("" if keys.is_file() else f"There is no {keys}: give the file with the Bedrock keys as --keys, then run this again."))
    say(f"{title}\nis in {site} as /blog/{options.slug}. Nothing is committed.\n\nChanged:\n" + ("\n".join(f"- {p}" for p in changed) or "- nothing, it was already there")
        + ("\n\nNo longer part of the article, for you to delete:\n" + "\n".join(f"- {p.relative_to(site)}" for p in left) if left else "") + f"\n\n{index.stdout.strip()}\n\n" + steps.how("publish"))

"""draft.md as the page a reader gets, and pictures of it at two widths."""
import base64
import html
import json
import re
import subprocess
import tempfile
from pathlib import Path

from state import SKILL, read

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
AUTHOR, WORDS_A_MINUTE = "Bishal Upadhyaya", 230
# Each width shows the other mode. Chrome draws no window narrower than 500, so the page is made as narrow as a phone when it is checked.
WIDTHS = {"wide": (1280, "light"), "phone": (500, "dark")}
PHONE = 390
TALL = 16000
MADE = re.compile(r"^(?=(?:figure|side)\()", re.M)     # where a figure file makes its figure


def tool(command, **more):
    out = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False, **more)
    if out.returncode:
        raise SystemExit(f"{Path(command[0]).name} failed: {(out.stderr or out.stdout)[-400:]}")
    return out.stdout


def fonts():
    """The site's faces, inside the page, so that it needs nothing beside it."""
    faces = (("body", "body", ""), ("body", "body-bold", "font-weight:600 900"), ("body", "body-italic", "font-style:italic"), ("display", "display", ""), ("mono", "mono", ""))
    data = {name: base64.b64encode((SKILL / "engine" / "fonts" / f"{name}.woff2").read_bytes()).decode() for _, name, _ in faces}
    return "".join(f"@font-face{{font-family:{family};src:url(data:font/woff2;base64,{data[name]}) format('woff2');{more}}}" for family, name, more in faces)


def drawings(run):
    """The article's figure files, in the order it shows them, and the picture beside its opening if it has one."""
    names = dict.fromkeys(re.findall(r"\]\((images/[^)]+\.js)\)", run.text("draft.md")))
    return [p for p in (*(run.dir / n for n in names), run.dir / "images" / "side.js") if p.is_file()]


def preview(run):
    text = run.text("draft.md")
    body = tool(["uvx", "-q", "--from", "markdown", "markdown_py", "-x", "tables", "-x", "fenced_code"], input=text)

    def drawn(match):
        alt, source = re.search(r'alt="(.*?)"', match[0]), html.unescape(re.search(r'src="(.*?)"', match[0])[1])
        if not source.endswith(".js"):
            return f"<figure>{match[0]}</figure>"
        return f'<figure data-name="{Path(source).stem}"><div class="stage" role="group" aria-label="{alt[1] if alt else ""}"></div></figure>'

    body = re.sub(r"<img[^>]*>", drawn, body)
    body = re.sub(r"<p>(<figure.*?)</figure></p>\s*<p><em>(.*?)</em></p>", r"\1<figcaption>\2</figcaption></figure>", body, flags=re.S)
    body = re.sub(r"<p>(<figure.*?</figure>)</p>", r"\1", body, flags=re.S)
    body = body.replace("<table>", '<div class="t"><table>').replace("</table>", "</table></div>")
    parts = []

    def section(match):
        parts.append(match[1])
        return f'<h2 id="part-{len(parts)}">{match[1]}</h2>'

    body = re.sub(r"<h2>(.*?)</h2>", section, body)
    minutes = max(1, round(len(re.sub(r"!\[.*?\]\(.*?\)", "", text).split()) / WORDS_A_MINUTE))
    body = re.sub(r"(<h1>.*?</h1>)(?:\s*<p><em>(.*?)</em></p>)?", lambda m: f'<header class="hero">{m[1]}' + (f'<p class="dek">{m[2]}</p>' if m[2] else "")
                  + f'<p class="by">{AUTHOR}, {minutes} minute read</p></header>', body, count=1, flags=re.S)
    if until := re.search(r"until:\s*(\d+)", read(run.dir / "images" / "side.js")):
        cut = body.find(f'<h2 id="part-{int(until[1]) + 1}">')
        cut = len(body) if cut < 0 else cut
        body = (f'<section class="split"><div><div class="inner">{body[:cut]}</div></div><aside class="side" aria-label="What was counted, as dots"><p class="big"></p><p class="what"></p>'
                f'<div class="field"></div></aside></section><div class="one">{body[cut:]}</div>')
    else:
        body = f'<div class="one">{body}</div>'
    title = re.sub(r"<[^>]+>", "", (re.search(r"<h1>(.*?)</h1>", body, re.S) or ["", run.name])[1])
    # Each figure keeps its own names, and the kit runs first.
    figures = "".join(f"\n{{\n{MADE.sub(f'shown[{json.dumps(p.stem)}] = ', read(p), count=1)}\n}}" for p in drawings(run))
    begin = "\nstart($('.post'), shown, want.has('still') ? { finished: true, ready: checked } : {})"
    code = read(SKILL / "engine" / "kit.js") + read(SKILL / "engine" / "cover.js") + read(SKILL / "engine" / "preview.js") + figures + begin
    path = run.dir / "preview.html"
    path.write_text(f'<!doctype html><html lang="en" data-theme="light"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>'
                    f"<style>{fonts()}{read(SKILL / 'engine' / 'page.css')}{read(SKILL / 'engine' / 'figures.css')}</style><body><main class='post'>{body}</main><button class='mode'>Dark</button>"
                    f'<script type="module">{code.replace("</script", "<\\/script")}</script></body></html>\n', encoding="utf-8")
    return path


def chrome(profile, width, tall, address, *more):
    """One headless run. The tests give it a home folder with no keychain in it, and without the mock one macOS puts up a dialog."""
    return subprocess.run([CHROME, "--headless=new", "--use-mock-keychain", f"--user-data-dir={profile}", "--hide-scrollbars", "--virtual-time-budget=6000", f"--window-size={width},{tall}", *more, address],
                          capture_output=True, text=True, timeout=120, check=False).stdout


def broken(address, profile):
    """What the page itself finds wrong at each width: a figure that fails, labels that overlap or run out, sideways scrolling."""
    found = []
    for name, (width, mode) in WIDTHS.items():
        page = chrome(profile, width, 900, f"{address}?still&mode={mode}" + (f"&width={PHONE}" if name == "phone" else ""), "--dump-dom")
        found += [f"{name}: {html.unescape(w)}" for faults in re.findall(r'data-faults="([^"]*)"', page[:4000]) for w in faults.split(" | ")]
        if "data-checked=" not in page:
            found.append(f"{name}: the figures did not finish drawing")
    return found


def cover(run, name):
    """One finished figure as a drawing on its own. broken() has already passed on this preview."""
    with tempfile.TemporaryDirectory() as profile:
        page = chrome(profile, 1280, 900, f"{(run.dir / 'preview.html').as_uri()}?still&mode=light&cover={name}", "--dump-dom")
    found = re.search(r'data-cover="([^"]*)"', page[:60000])
    if not found:
        why = re.search(r'data-faults="([^"]*)"', page[:4000])
        raise SystemExit(f"{name} can't be the cover: {html.unescape(why[1]) if why else 'it has no svg drawing in it'}")
    return html.unescape(found[1])


def card(title, drawing):
    """The picture a shared link shows, 1200 by 630: the title over the cover, on the light page."""
    with tempfile.TemporaryDirectory() as folder:
        page, picture = Path(folder) / "card.html", Path(folder) / "card.png"
        page.write_text(f'<!doctype html><html data-theme="light"><meta charset="utf-8"><style>{fonts()}{read(SKILL / "engine" / "page.css")}'
                        "body{width:1200px;height:630px;padding:58px 72px 54px;display:flex;flex-direction:column;justify-content:space-between;overflow:hidden}"
                        f"h1{{font:600 {74 if len(title) < 60 else 62}px/1.06 var(--font-display);letter-spacing:-.03em;color:var(--paper);margin:0;max-width:1000px;text-wrap:balance}}"
                        "div{display:flex;justify-content:space-between;align-items:flex-end;gap:60px}svg{display:block;height:252px;max-width:760px}p{font:600 34px var(--font-display);letter-spacing:-.02em;color:var(--content-identity);margin:0}"
                        f"</style><h1>{html.escape(title)}</h1><div>{drawing}<p>bishal.ai</p></div></html>", encoding="utf-8")
        chrome(Path(folder) / "profile", 1200, 630, page.as_uri(), f"--screenshot={picture}")
        if not picture.is_file():
            raise SystemExit("Chrome made no picture for the shared link")
        return picture.read_bytes()


def shots(run, folder):
    """Pictures of the whole page, cut into pieces that stay readable."""
    address = preview(run).as_uri()
    with tempfile.TemporaryDirectory() as profile:
        if found := broken(address, profile):
            raise SystemExit("the page is broken, so nobody was asked to look at it yet:\n- " + "\n- ".join(found))
        for name, (width, mode) in WIDTHS.items():
            chrome(profile, width, TALL, f"{address}?still&mode={mode}", f"--screenshot={folder / f'{name}.png'}")
    tool(["uvx", "-q", "--from", "pillow", "python", "-I", str(SKILL / "engine" / "cut.py"), str(folder)])
    found = sorted(folder.glob("*-*.png"))
    if not found:
        raise SystemExit("Chrome made no pictures of the page")
    return found

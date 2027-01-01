"""Breaks every rule once and sees that the script notices. `python3 tests/test_rules.py`, under a minute on a quiet Mac."""
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from world import FLAT, GOLDEN, NOTES, TITLE, World, at_draft, closing, endings, golden, headings, plain_draft

FIRST = "It's tempting to fix a test suite the same way."
ROW = "| The same thing twice | Two tests, one rule | Delete one | 40 |"
CAPTION = "*The same suite on the same machine, before and after.*"


def swap(old, new, count=1):
    text = golden()
    assert old in text, old
    return text.replace(old, new, count)


def after(extra):
    return swap(FIRST, extra + "\n\n" + FIRST)


def choppy():
    return re.sub(r", (and|but|so|because) ", lambda m: f". {m[1].capitalize()} ", golden()).replace(". And ", ". It is so. ")


# (what was broken, the draft, what the script has to say)
FAULTS = [
    ("another title", swap(TITLE, "My suite took 14 minutes"), "the author picked"),
    ("a heading the author didn't agree to", swap("## Break the code on purpose", "## Test it"), "not the ones the author agreed to"),
    ("a heading left out", swap("## What no timer will tell you\n\n", ""), "not the ones the author agreed to"),
    ("far too short", golden()[:3500], "words, and it should be"),
    ("far too long", golden() + "\n\nOne more plain line for you to read." * 150, "words, and it should be"),
    ("choppy sentences", choppy(), "choppy"),
    ("a run-on sentence", after("You add a rule " + "and then you add another one because the first was skipped " * 6 + "again."), "a sentence of"),
    ("a wall of text", after("You add a rule and the agent skips it, so you add one more to the same file. " * 8), "a paragraph of"),
    ("questions to the reader", after("So what do you do? Do you add a rule? Does it help you?"), "questions to the reader"),
    ("all about the author", re.sub(r"\byour?\b", "my", golden()), "make the argument about the reader"),
    ("opens on the author", swap("Picture a café", "I picture a café"), "the first paragraph is about you"),
    ("machine words", after("This is a crucial and robust step for you."), "say it in a plain word"),
    ("filler", after("It's worth noting that you can skip this."), "say it in a plain word"),
    ("a dash", after("Your tests are slow \u2014 all of them."), "use a period"),
    ("curly quotes", after("Your agent says \u201cdone\u201d too early."), "use a period"),
    ("a line of Zen", after("Like an old Zen story, you carry the raft."), "no Zen"),
    ("eli5", after("A skill is a set of written instructions your agent follows."), "don't define it"),
    ("a second table", after("| a | b |\n|---|---|\n| c | d |"), "table blocks"),
    ("a wordy table cell", swap(ROW, ROW.replace("Two tests, one rule", "Two tests that both check the same rule")), "table cell"),
    ("a wide table", re.sub(r"(?m)^(\|.*\|)$", r"\1 x |", golden()).replace("| x |\n| R", "|---|\n| R", 1), "columns"),
    ("code everywhere", after("```\na\n```") + "\n\n```\nb\n```", "code blocks"),
    ("a long code block", after("```\n" + "x\n" * 9 + "```"), "a code block of"),
    ("no figures", re.sub(r"!\[.*?\]\(.*?\)\n\n\*[^*]+\*\n", "", golden()), "figures, and an article"),
    ("a missing figure", swap("images/minutes.js", "images/none.js"), "is not a file"),
    ("a loose drawing", swap("images/minutes.js", "images/minutes.svg"), "is a loose drawing"),
    ("a figure without a caption", swap(CAPTION, ""), "no caption"),
    ("a figure nobody can hear", re.sub(r"!\[[^\]]*\]\(images/minutes.js\)", "![minutes](images/minutes.js)", golden()), "alt text"),
    ("a table beside a figure", swap(CAPTION, CAPTION + "\n\n| a | b |\n|---|---|\n| c | d |"), "straight after"),
    ("the author's typing quoted", after('You might say "stop being so slow bro" to it.'), "is what you typed"),
    ("a name to keep out", after("You could build this at Acme Widgets."), "keep-out"),
]


def gate(name, passed, detail=""):
    print(("ok    " if passed else "FAIL  ") + name + ("" if passed else f"\n      {detail[:600]}"))
    return passed


def faults():
    w = at_draft()
    w.put("images/minutes.svg", "<svg/>")
    w.put("draft.md", golden())
    clean = w.run("next")
    results = [gate("the accepted article passes every rule", "6-story" in clean, clean)]
    for name, text, expected in FAULTS:
        w.put("draft.md", text)
        said = w.run("next")
        results.append(gate(f"caught: {name}", expected in said and text != golden(), said))
    w.put("draft.md", golden())
    def redraw(name, change):
        w.put(f"images/{name}", change((GOLDEN / "images" / name).read_text()))
        said = w.run("next")
        w.put(f"images/{name}", (GOLDEN / "images" / name).read_text())
        return said

    for name, file, change, expected in (
            ("a figure in another color", "counter.js", lambda c: c.replace('class="shelf"', 'stroke="#ff0000"'), "has colors of its own (#ff0000)"),
            ("a color in the picture beside the opening", "side.js", lambda c: c + "// rgb(1 2 3)", "has colors of its own (rgb()"),
            ("a figure in another font", "calls.js", lambda c: c.replace('class="name"', 'style="font-size:9px"'), "sets its own type"),
            ("a figure that moves by itself", "event.js", lambda c: c + "setInterval(() => {}, 100)", "moves by itself"),
            ("a replay button", "calls.js", lambda c: c.replace("ms, or one dot", "Play again"), "has a replay button"),
            ("a figure that doesn't say how it plays", "recording.js", lambda c: c.replace("plays: 'once', ", ""), "doesn't say how it plays"),
            ("a figure that doesn't say its size", "calls.js", lambda c: c.replace("size: 'margin', ", ""), "doesn't say its size"),
            ("a figure that is too tall", "setup.js", lambda c: c.replace("height: 200", "height: 296"), "is 296 high"),
            ("a second process that repeats", "recording.js", lambda c: c.replace("plays: 'once'", "plays: 'loop'"), "all repeat"),
            ("a third green panel", "setup.js", lambda c: c.replace("size: 'column'", "size: 'column', panel: true"), "3 figures are on the green panel"),
            ("two alike in a row", "recording.js", lambda c: c.replace("size: 'wide'", "size: 'column'"), "follow each other in the same size"),
            ("a figure under another name", "recording.js", lambda c: c.replace("figure('recording'", "figure('record'"), "or nothing is drawn")):
        results.append(gate(f"caught: {name}", expected in (said := redraw(file, change)), said))
    results.append(gate("the redrawn article passes again", "6-story" in (said := w.run("next")), said))
    w.gone()
    return results


def early():
    """The steps before the draft, and approvals nobody but the author can give."""
    w, out = World(), []
    (w.root / "short.txt").write_text("hello")
    out.append(gate("refused: a chat with nothing in it", "is it the right chat" in w.run("start", str(w.root / "short.txt"), "post") and not w.dir.exists()))
    (w.root / "chat.txt").write_text("[1] AUTHOR: hi\n\n" + "word " * 300)
    w.run("start", str(w.root / "chat.txt"), "post")
    out.append(gate("next asks for notes first", "step 1-notes" in w.run("next")))
    out.append(gate("the same article is found from any folder", "step 1-notes" in w.run("next", cwd="/")))
    for cut, expected in (("| Before | 14 minutes | [12] |", "rows of proof"), ("https://example.com/slow-tests", "already published"), ("## Keep out", "Keep out"), ("## The change", "The change")):
        w.put("notes.md", NOTES.replace(cut, ""))
        out.append(gate(f"caught: notes without \"{cut[:24]}\"", expected in (said := w.run("next")) and "1-notes" in said, said))
    w.put("notes.md", NOTES)
    offer = "".join(f"## {t}\nReader gets: a way to do it\nProof: 14 minutes\n\n" for t in (TITLE, "Two good words here", "Three good words here"))
    for text, expected in ((offer.replace("Two good", "My two good"), "about the reader"), (offer.replace("Proof: 14 minutes", "", 1), "no Proof: line"), ("## One title\nReader gets: a\nProof: b\n", "three to five")):
        w.put("titles.md", text)
        out.append(gate(f"caught: titles, {expected}", expected in (said := w.run("next")), said))
    w.author("looks good")
    w.put("titles.md", offer)
    w.run("next")
    out.append(gate("refused: a yes from before the titles were shown", "has not said" in w.run("author", "titles", "looks good", "1")))
    w.author("sure first", kind="assistant")
    out.append(gate("refused: a yes the agent typed", "has not said" in w.run("author", "titles", "sure first", "1")))
    out.append(gate("the agent may stop while the author decides", w.stop("Which one?") == ""))
    w.author([], toolUseResult={"questions": [], "answers": {"Which?": "The first title"}})
    out.append(gate("a picked option counts as the author's word", "agreed" in (said := w.run("author", "titles", "the first title", "1")), said))
    w.put("headings.md", headings().replace("## Break the code on purpose", "## Conclusion"))
    out.append(gate("caught: a heading that says nothing", "tells the reader nothing" in w.run("next")))
    w.put("headings.md", headings(proof=False))
    w.run("next")
    w.author("looks good")
    w.run("author", "headings", "looks good")
    out.append(gate("caught: a heading without proof", "4-proof" in (said := w.run("next")) and 'no "Proof:" line' in said, said))
    w.put("headings.md", headings().replace("## Break the code on purpose", "## Break your code on purpose"))
    out.append(gate("a heading changed later goes back to the author", "3-headings" in w.run("next")))
    w.gone()
    return out


def later():
    """Voice, lines, look, show, and the hooks."""
    w, out = at_draft(), []
    w.put("draft.md", plain_draft())
    out.append(gate("refused: keeping a draft whose story nobody has judged", "NOT READY" in w.run("keep")))
    w.run("judge", "story", JUDGE_SAYS="The suite was passing")
    out.append(gate("caught: a passage that works against the story", "story1.1" in (said := w.run("next")) and "NOT READY" in w.run("keep"), said))
    w.put("draft.md", plain_draft().replace("The suite was passing, so", "Every run passed, so"))
    out.append(gate("a changed paragraph is read again for the story", "story: 1 paragraphs not judged" in (said := w.run("next")), said))
    w.run("judge", "story")
    out.append(gate("the plain draft can be kept", "saved" in (said := w.run("keep")), said))
    out.append(gate("refused: judging lines before the panel", "7-voice comes first" in w.run("judge", "lines")))
    w.put("draft.md", golden())
    out.append(gate("a voiced draft needs a panel", "no panel" in w.run("next")))
    w.run("judge", "panel", JUDGE_LIKES="plain")
    out.append(gate("caught: a voice that readers like less", "beat the voiced one" in (said := w.run("next")), said))
    w.run("judge", "panel")
    out.append(gate("a winning voice moves on to the ending", "8-ending" in (said := w.run("next")), said))
    for name, text, expected in (("one ending", endings().split("## The habit")[0], "three, the best first"), ("two that are the same", endings(closing()), "nearly the same"),
                                 ("one that stops on the author", endings("The suite used to be slow, and nobody ran it until something had broken again.\n\nThe old one had missed the same bug, and I hadn't noticed."), "stops on you"),
                                 ("one that goes on too long", endings("You add a rule and wait. " * 30), "20 to 110")):
        w.put("endings.md", text)
        out.append(gate(f"caught: endings, {name}", expected in (said := w.run("next")), said))
    w.put("endings.md", endings(FLAT))
    out.append(gate("endings need a judge", "check.py judge ending" in w.run("next")))
    w.run("judge", "ending")
    out.append(gate("caught: an ending that is one more anecdote", "leaves the reader no next move" in (said := w.run("next")), said))
    w.put("endings.md", endings())
    w.run("judge", "ending")
    out.append(gate("the ending waits for the author", "waiting for the author" in (said := w.run("next")) and w.stop("Which one?") == "", said))
    out.append(gate("refused: picking the ending for the author", "has not said" in w.run("author", "endings", "the first", "1")))
    w.author("the second one")
    w.run("author", "endings", "the second one", "2")
    out.append(gate("caught: a draft that closes on another ending", "word for word" in (said := w.run("next")), said))
    w.put("draft.md", golden().replace(closing(), endings().split("## The habit\n")[1].split("\n\n## ")[0]))
    out.append(gate("the picked ending moves on to the lines", "9-lines" in (said := w.run("next")), said))
    w.run("judge", "lines", JUDGE_SAYS="I planted 20 bugs")
    said = w.run("next")
    ids = dict(re.findall(r"(facts|private|style|reader)(1\.1)", said))
    out.append(gate("findings stay owed until they are answered", len(ids) == 4, said))
    out.append(gate("refused: defending a fact without its source", "defended with its source" in w.run("answer", "facts1.1", "it is true because I say so")))
    out.append(gate("a fact with its message is accepted", "answered" in w.run("answer", "facts1.1", "the count is in [2] of the chat")))
    out.append(gate("refused: clearing something private for the author", "only the author" in w.run("answer", "private1.1", 'they said "that is fine"')))
    w.author("that is fine")
    out.append(gate("the author clears it", "answered" in w.run("answer", "private1.1", 'they said "that is fine"')))
    w.run("answer", "style1.1", "the line is plain and connected")
    w.put("draft.md", w.get("draft.md").replace("I planted 20 bugs this way and 18 were caught.", "I planted 20 bugs this way, and 18 of them were caught."))
    said = w.run("next")
    out.append(gate("a changed paragraph is judged again, and only that one", "facts: 1 paragraphs not judged" in said, said))
    w.run("judge", "lines")
    said = w.run("next")
    out.append(gate("then somebody has to look at the page", "10-look" in said, said))
    said = w.run("judge", "look")
    out.append(gate("the page is drawn at two widths", "0 problems" in said and len(list((w.dir / ".run" / "shots").glob("phone-*.png"))) > 1, said))
    out.append(gate("the author has to be shown it", "11-show" in w.run("next")))
    said = w.run("show")
    out.append(gate("show names links that go nowhere", "whole file" in said, said))
    out.append(gate("everything is clean at the end", "Every gate is clean" in (said := w.run("next")) and w.stop() == "", said))
    w.put("draft.md", w.get("draft.md").replace("It's tempting to fix", "One more line that nobody has checked for you.\n\nIt's tempting to fix"))
    out.append(gate("a late change opens the gates again", "9-lines" in w.run("next") and '"block"' in w.stop()))
    blocked = [w.stop() for _ in range(4)]
    out.append(gate("the Stop hook lets go after three tries, and says so", all('"block"' in b for b in blocked[:2]) and "NOT FINISHED" in blocked[3], str(blocked)))
    out.append(gate("a question is sent back to the chat once, then goes through", "look for the answer in chat.txt" in w.stop("Why did you?") and "waiting for you" in w.stop("Why did you?")))
    out.append(gate("background work may finish first", w.stop(background_tasks=[{"id": 1}]) == ""))
    (w.dir / "headings.md").write_bytes(b"\xff\xfe")
    out.append(gate("a broken file doesn't wave the agent through", "NOT FINISHED" in w.stop()))
    w.put("headings.md", headings())
    raw = "writing/post/.run/raw/facts-01.json"
    line = "Take a copy of your code, put one small bug in it, and run the suite to see whether any test fails"
    for name, said, refused in (
            ("writing a verdict", w.run("guard", send={"tool_name": "Write", "tool_input": {"file_path": f"/x/{raw}"}}), True),
            ("deleting a verdict", w.bash(f"rm {raw}"), True), ("redirecting into a verdict", w.bash(f"echo '{{}}' > {raw}"), True),
            ("approving through the record", w.bash("python3 -c \"open('writing/post/.run/titles.json','w')\""), True),
            ("starting a judge by hand", w.bash("cat draft.md | claude --model opus -p 'is it good'"), True),
            ("a subagent judging a line, however it is asked", w.run("guard", send={"tool_name": "Agent", "tool_input": {"prompt": f"Which of these lines are strong? {line}"}}), True),
            ("a subagent pointed at the draft", w.run("guard", send={"tool_name": "Agent", "tool_input": {"prompt": "read post/draft.md and tell me what you think"}}), True),
            ("reading a verdict", w.bash(f"cat {raw} 2>/dev/null"), False), ("reading one next to other work", w.bash(f"cat {raw}; rm /tmp/x 2>&1"), False),
            ("the script itself", w.bash("python3 -I ~/.claude/skills/chat-to-blog/check.py next 2>&1 | grep .run"), False),
            ("a subagent doing research", w.run("guard", send={"tool_name": "Agent", "tool_input": {"prompt": "find what is published on enforcing agent skills"}}), False)):
        out.append(gate(f"guard {'refuses' if refused else 'allows'}: {name}", ('"deny"' in said) == refused, said))
    out.append(gate("refused: closing for the author", "has not said" in w.run("close", "ship it")))
    w.author("ship it")
    out.append(gate("the author closes it, and the hooks go quiet", "closed" in w.run("close", "ship it") and w.stop() == "" and w.bash(f"rm {raw}") == ""))
    w.gone()
    return out


# A page that only a browser can see is broken: (what, the figure, what the page has to say)
PAGE = "figure('f', { plays: 'loop', height: 120 }, ({ W, wide, pill, wire, label, title }) => { %s })"
BROKEN = [
    ("nothing", "const a = wide / 2 + 1, w = wire(`M${wide + 1},60H${W - wide - 1}`); pill(a, 60, 'Agent'); pill(W - a, 60, 'Script'); return t => t.send(w)", ""),
    ("nothing, when a name is long", "pill(W / 2, 60, 'A long name for a box'); return async () => {}", ""),
    ("labels on top of each other", "title(0, 40, 'The first words'); title(20, 42, 'The second words'); return async () => {}", "overlap"),
    ("a label that runs into a box", "pill(60, 60, 'Agent'); label(110, 64, 'the line'); return async () => {}", '"the line" runs into a box'),
    ("a label that runs into a box only on a phone", "pill(60, 60, 'Agent'); label(W / 2, 64, 'some words that are quite long, too'); return async () => {}", "'phone: f: "),
    ("a label that runs out", "title(W - 40, 40, 'Words that go on past the edge of it'); return async () => {}", "runs out of the figure"),
    ("a figure that fails to draw", "return nothing.here", "did not finish drawing"),
    ("a figure that fails as it plays", "return async () => { missing() }", "missing is not defined"),
]


def pages():
    """Broken figures, opened in a real browser."""
    w = World()
    look = "import sys; sys.path.insert(0, sys.argv[1]); import render; from state import Run; run = Run(sys.argv[2]); print(render.broken(render.preview(run).as_uri(), sys.argv[3]))"

    def one(case):
        n, (name, code, expected) = case
        folder = w.root / "writing" / f"page-{n}"
        (folder / "images").mkdir(parents=True)
        (folder / "draft.md").write_text("# A title\n\nSome text.\n\n![What the figure shows](images/f.js)\n\n*A caption.*\n")
        (folder / "images" / "f.js").write_text(PAGE % code)
        out = subprocess.run([sys.executable, "-I", "-c", look, str(w.skill / "engine"), folder.name, str(w.root / f"chrome-{n}")], env=w.env, cwd=w.root, capture_output=True, text=True, timeout=100, check=False)
        said = out.stdout + out.stderr
        return gate(f"the page notices: {name}", expected in said if expected else said.strip() == "[]", said)

    with ThreadPoolExecutor(3) as few:
        done = list(few.map(one, enumerate(BROKEN)))
    w.gone()
    return done


def publishing():
    """An article going into a small stand-in for the site: a folder under git whose index command only counts the articles."""
    w, out = World(), []
    site, post = w.root / "site", w.root / "writing" / "old-post"
    (site / "scripts" / "moksha").mkdir(parents=True)
    index = site / "scripts" / "moksha" / "build-index.mjs"
    index.write_text("import { readdirSync } from 'node:fs'\nconsole.log(`index: ${readdirSync('src/content/blog').length} articles`)\n")
    git = lambda *a: subprocess.run(["git", "-C", str(site), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, check=True).stdout
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "site")
    # Only what an article from before this skill has: the draft, its pictures and its notes.
    shutil.copytree(GOLDEN / "images", post / "images")
    (post / "notes.md").write_text(NOTES)
    (post / "example").mkdir()
    (post / "example" / "check.py").write_text("print('hello')\n")
    (post / "draft.md").write_text(golden())
    publish = lambda *more, **env: w.run("publish", str(post / "draft.md"), "--slug", "skill-rules", "--name", "Skill rules", "--cover", "counter", "--site", str(site), *more, **env)
    held = lambda: {str(p.relative_to(site)): p.read_bytes() for p in site.rglob("*") if p.is_file() and ".git" not in p.parts}
    empty = held()

    said = publish()
    out.append(gate("refused: publishing a link that goes nowhere", "(LINK) goes nowhere" in said and "line " in said and held() == empty, said))
    ready = golden().replace("(LINK)", "(example/check.py)")
    (post / "draft.md").write_text(ready.replace("It's tempting to fix", "You could build this at Acme Widgets. It's tempting to fix"))
    out.append(gate("refused: publishing a name to keep out", "keep-out" in (said := publish()) and held() == empty, said))
    (post / "draft.md").write_text(ready)
    out.append(gate("refused: a name too long for the button", "room for 28" in w.run("publish", str(post / "draft.md"), "--slug", "a", "--name", "x" * 29, "--cover", "counter", "--site", str(site))))
    out.append(gate("refused: a folder that isn't the site", "not a checkout of the site" in w.run("publish", str(post / "draft.md"), "--slug", "a", "--name", "x", "--cover", "counter", "--site", str(post))))

    said = publish("--date", "2026-12-30")
    first, blog, public = held(), "src/content/blog/skill-rules", "public/blog/skill-rules"
    expected = {f"{blog}/index.md", f"{blog}/cover.svg", f"{public}/share.png", f"{public}/check.py.txt", "src/lib/figures/kit.js", "src/lib/figures/figures.css"}
    expected |= {f"{blog}/images/{p.name}" for p in (GOLDEN / "images").glob("*.js")}
    out.append(gate("publishing writes the article, its figures, its pictures and its file, and nothing else", first.keys() - empty.keys() == expected, said + str(first.keys() ^ empty.keys() ^ expected)))
    page = first.get(f"{blog}/index.md", b"").decode()
    out.append(gate("the page opens with its title, its line, its date and its short name", all(f"\n{k}: " in page for k in ("title", "description", "shortName")) and "\ndate: 2026-12-30\n" in page and "\n# " not in page, page[:500]))
    out.append(gate("the title and its line have the apostrophes that the text gets", not re.search(r"\w'\w", page.split("---")[1]) and "’" in page.split("---")[1], page[:500]))
    out.append(gate("a linked file is served as text, from the article's own address", "](../../../../public/blog/skill-rules/check.py.txt)" in page))
    out.append(gate("Moksha's index is refreshed, and nothing is committed", "index: 1 articles" in said and git("rev-list", "--count", "HEAD").strip() == "1" and not git("diff", "--cached", "--name-only"), said))
    out.append(gate("publishing again changes nothing", "nothing, it was already there" in (said := publish()) and held() == first, said))
    (post / "draft.md").write_text(ready.replace("The owner buys a faster machine,", "The owner then buys a faster machine,"))
    said, now = publish(), held()
    out.append(gate("a corrected article changes only its page, and keeps its date", {p for p in now if now[p] != first.get(p)} == {f"{blog}/index.md"} and b"\ndate: 2026-12-30\n" in now[f"{blog}/index.md"], said))
    publish("--date", "2027-01-05")
    out.append(gate("--date moves it to another day", b"\ndate: 2027-01-05\n" in held()[f"{blog}/index.md"]))
    kept = held()
    said = w.run("publish", str(post / "draft.md"), "--slug", "another-address", "--name", "Skill rules", "--cover", "counter", "--site", str(site))
    out.append(gate("refused: an article that is already there under another address", "already in the site as /blog/skill-rules" in said and held() == kept, said))
    index.write_text("console.error('no keys here'); process.exit(1)\n")
    out.append(gate("an index that can't be refreshed is reported", "Moksha does not know it yet" in (said := publish()) and "no keys here" in said and "--keys" in said, said))
    w.gone()
    return out


if __name__ == "__main__":
    with ThreadPoolExecutor(5) as pool:
        done = [r for part in pool.map(lambda f: f(), (faults, early, later, pages, publishing)) for r in part]
    print(f"\n{sum(done)} of {len(done)}")
    sys.exit(not all(done))

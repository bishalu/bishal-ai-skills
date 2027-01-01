"""What a script can tell about an article. Each limit comes from drafts the author kept or turned down."""
import difflib
import re

from state import plain, read

WORDS = (1000, 2300)
SENTENCE = (15, 22)         # average words: 13 read as choppy, 17 to 19 were the ones that were kept
LONGEST_SENTENCE, LONGEST_PARAGRAPH = 48, 115
QUESTIONS, TABLES, CODE_BLOCKS, CODE_LINES = 2, 1, 1, 5
CELL, COLUMNS = 5, 4        # words in a cell, columns
FIGURES = (2, 7)
HIGH, PANELS = 200, 2
YOU_TO_I = 0.75
ENDING, SAME_ENDING = (20, 110), 0.6
BANNED = re.compile(r"(?i)\b(additionally|crucial|delv\w+|enhanc\w+|foster\w*|landscape|pivotal|showcas\w+|testament|underscor\w+|vibrant|seamless\w*|empower\w*"
                    r"|leverag\w+|unlock\w*|robust|streamlin\w+|utiliz\w+|paradigm|flywheel|best-in-class|cutting-edge|game-changer|in order to|that being said"
                    r"|it's worth noting|important to note|at the end of the day|without further ado|in this (?:article|post|blog)|serves as|stands as)\b")
ZEN = re.compile(r"(?i)\b(zen|sutras?|buddh\w+|enlighten\w+|koans?|mindful\w*|thich)\b")
ELI5 = re.compile(r"(?i)\ban? (skill|agent|repo|repository|prompt|hook|llm|commit|script|subagent) is an? ")
DASH = re.compile(r"[—–]|\s--?\s|[“”‘’]")
FIRST = re.compile(r"\b(I|I'(?:m|ve|d|ll)|[Mm]y|[Mm]ine|[Mm]e|[Ww]e|[Oo]ur)\b")
SECOND = re.compile(r"(?i)\byou(?:r|rs|rself|'re|'ve|'ll|'d)?\b")
WEAK_HEADING = re.compile(r"(?i)^(introduction|background|overview|architecture|results?|conclusions?|summary|final thoughts|next steps|the (problem|solution))$")
RULE_ROW = re.compile(r"^\|[-| :]+\|$", re.M)
IMAGE = re.compile(r"^!\[(.*?)\]\((.*?)\)$", re.S)


def blocks(text):
    """The article as (kind, text), in order."""
    found = []
    for part in re.split(r"(```.*?```)|\n\s*\n", text, flags=re.S):
        part = (part or "").strip()
        if not part:
            continue
        kind = ("code" if part.startswith("```") else "heading" if part.startswith("#") else "table" if part.startswith("|") else "figure" if IMAGE.match(part)
                else "caption" if re.fullmatch(r"\*[^*]+\*", part, re.S) else "quote" if part.startswith(">") else "list" if re.match(r"[-*] |\d+\. ", part) else "prose")
        found.append((kind, part))
    return found


def under(text):
    """[(heading, everything under it)] for a file of options, each under ##."""
    parts = re.split(r"^## (?:\d+\. )?(.+)$", text, flags=re.M)
    return [(parts[i].strip(), parts[i + 1].strip()) for i in range(1, len(parts), 2)]


def ending_problems(options):
    found = [] if len(options) == 3 else [f"endings.md offers {len(options)} endings: three, the best first, each under ##"]
    for name, text in options:
        words, last = len(text.split()), text.split("\n\n")[-1]
        if not ENDING[0] <= words <= ENDING[1]:
            found.append(f"\"{name}\" has {words} words, {ENDING[0]} to {ENDING[1]}")
        if FIRST.search(last) and not SECOND.search(last):
            found.append(f"\"{name}\" stops on you, and its last paragraph should speak to the reader: \"{last[:70]}\"")
    pairs = [(a, b) for i, (_, a) in enumerate(options) for _, b in options[i + 1:]]
    if any(difflib.SequenceMatcher(None, plain(a).split(), plain(b).split(), autojunk=False).ratio() > SAME_ENDING for a, b in pairs):
        found.append("two of the endings are nearly the same: three that differ in kind")
    return found


def sentences(paragraph):
    return re.split(r"(?<=[.?!:])\s+(?=[A-Z\"`])", " ".join(paragraph.split()))


def headings(text):
    return [part.lstrip("# ").strip() for kind, part in blocks(text) if kind == "heading" and part.startswith("## ")]


def title(text):
    return next((part[2:].strip() for kind, part in blocks(text) if kind == "heading" and part.startswith("# ")), "")


def title_problems(words):
    found = []
    if FIRST.search(words):
        found.append(f"the title \"{words}\" is about you, and it should be about the reader")
    if len(words.split()) > 16:
        found.append(f"the title \"{words}\" has {len(words.split())} words, 16 at most")
    return found


def language(parts):
    found, prose = [], [p for k, p in parts if k == "prose"]
    for kind, part in parts:
        if kind == "code":
            continue
        # Inline code, links and table rules are not prose.
        words = re.sub(r"`[^`]*`|\]\([^)]*\)|^\|[-| :]+\|$", " ` ", part, flags=re.M)
        for pattern, why in ((BANNED, "say it in a plain word"), (ZEN, "no Zen in a technical article"), (DASH, "use a period, a comma or a straight quote"),
                             (ELI5, "the reader builds with agents, so don't define it")):
            found += [f"\"{words[max(0, m.start() - 25):m.end() + 15].strip()}\": {why}" for m in pattern.finditer(words)]
    said = [s for p in prose for s in sentences(p)]
    if not said:
        return [*found, "there is no prose yet"]
    average = sum(len(s.split()) for s in said) / len(said)
    if average < SENTENCE[0]:
        found.append(f"sentences average {average:.1f} words, which reads as choppy: join the ones that belong together, {SENTENCE[0]} to {SENTENCE[1]} on average")
    if average > SENTENCE[1]:
        found.append(f"sentences average {average:.1f} words, which reads as run-on: {SENTENCE[0]} to {SENTENCE[1]} on average")
    found += [f"a sentence of {len(s.split())} words, {LONGEST_SENTENCE} at most: \"{s[:70]}...\"" for s in said if len(s.split()) > LONGEST_SENTENCE]
    found += [f"a paragraph of {len(p.split())} words, {LONGEST_PARAGRAPH} at most: \"{p[:70]}...\"" for p in prose if len(p.split()) > LONGEST_PARAGRAPH]
    asked = [s for s in said if s.endswith("?")]
    if len(asked) > QUESTIONS:
        found.append(f"{len(asked)} questions to the reader, {QUESTIONS} at most: " + "; ".join(f"\"{q[:50]}\"" for q in asked))
    body = "\n".join(prose)
    you, me = len(SECOND.findall(body)), len(FIRST.findall(body))
    if you < me * YOU_TO_I:
        found.append(f"\"I\" and \"my\" {me} times against \"you\" and \"your\" {you} times: make the argument about the reader's work, with yours as the example")
    if FIRST.search(prose[0]):
        found.append("the first paragraph is about you: open on the reader's problem")
    return found


def show(parts, folder):
    """Tables, code and figures."""
    found, kinds = [], [k for k, _ in parts]
    for kind, most, instead in (("table", TABLES, "keep the one the argument rests on and tell the others in a sentence or two with the best example"),
                                ("code", CODE_BLOCKS, "show a flow as a diagram, or say it in a sentence")):
        if kinds.count(kind) > most:
            found.append(f"{kinds.count(kind)} {kind} blocks, {most} at most: {instead}")
    for kind, part in parts:
        if kind == "code" and len(part.splitlines()) - 2 > CODE_LINES:
            found.append(f"a code block of {len(part.splitlines()) - 2} lines, {CODE_LINES} at most: link the full file")
        if kind == "table":
            rows = [[c.strip() for c in row.strip("|").split("|")] for row in part.splitlines() if not RULE_ROW.match(row)]
            if len(rows[0]) > COLUMNS:
                found.append(f"a table with {len(rows[0])} columns, {COLUMNS} at most")
            wordy = [c for row in rows for c in row if len(c.split()) > CELL]
            if wordy:
                found.append(f"{len(wordy)} table cells over {CELL} words, such as \"{max(wordy, key=len)[:60]}\": a few words in each")
    if not FIGURES[0] <= kinds.count("figure") <= FIGURES[1]:
        found.append(f"{kinds.count('figure')} figures, and an article has {FIGURES[0]} to {FIGURES[1]}: a flow as a diagram, a quantity as a graph")
    if (beside := folder / "images" / "side.js").is_file():
        found += drawing(beside, "images/side.js")
    for n, (kind, part) in enumerate(parts):
        after, near = kinds[n + 1:n + 2], kinds[n + 1:n + 3]
        if kind == "figure":
            small = "size: 'small'" in read(folder / IMAGE.match(part)[2])       # a small picture in the text explains itself
            found += figure(IMAGE.match(part), folder) + ([] if after == ["caption"] or small else [f"{IMAGE.match(part)[2]} has no caption line (*in italics*) under it"])
            if "table" in near[:2 if after == ["caption"] else 1]:
                found.append(f"a table straight after {IMAGE.match(part)[2]}: keep one of the two")
        if kind == "table" and after == ["figure"]:
            found.append("a figure straight after a table: keep one of the two")
    return found


def figure(image, folder):
    alt, name = image[1], image[2]
    path = folder / name
    if not name.startswith("images/") or not path.is_file():
        return [f"{name} is not a file in images/"]
    found = [] if len(alt.split()) >= 8 else [f"{name}: the alt text should tell someone who can't see it what it shows"]
    if path.suffix == ".svg":
        return [*found, f"{name} is a loose drawing: make it a .js file on engine/kit.js, so it has the look and the motion of the others"]
    return found + (drawing(path, name) if path.suffix == ".js" else [])


def rhythm(parts, folder):
    """Figures that all look and move alike make a page monotonous to scroll."""
    names = [IMAGE.match(p)[2] for k, p in parts if k == "figure"]
    code = {n: read(folder / n) for n in names if (folder / n).is_file()}
    looks = [(n, (re.search(r"size: '(\w+)'", c) or [0, ""])[1], "panel: true" in c) for n, c in code.items()]
    loops, panels = [n for n, c in code.items() if "plays: 'loop'" in c], [n for n, _, panel in looks if panel]
    found = [f"{a[0]} and {b[0]} follow each other in the same size on the same ground: change one" for a, b in zip(looks, looks[1:], strict=False) if a[1:] == b[1:]]
    if len(loops) > 1:
        found.append(f"{', '.join(loops)} all repeat, and one process in an article does: make the others still, or play once")
    if len(panels) > PANELS:
        found.append(f"{len(panels)} figures are on the green panel, and {PANELS} is the most: draw the others on the page")
    return found


def drawing(path, name):
    """A figure's own file. The kit holds the colors, the sizes and the motion, so none of them belong in here."""
    code, found = path.read_text(encoding="utf-8"), []
    if path.stem != "side":
        if f"figure('{path.stem}'" not in code:
            found.append(f"{name} should call figure('{path.stem}', ...), or nothing is drawn")
        if not re.search(r"plays: '(still|once|loop|choice)'", code):
            found.append(f"{name} doesn't say how it plays: 'still' unless moving teaches something, 'once', 'loop' for one process, 'choice' where the reader decides")
        if not re.search(r"size: '(small|margin|column|wide)'", code):
            found.append(f"{name} doesn't say its size: 'small', 'margin', 'column' or 'wide'")
        if (high := re.search(r"height: (\d+)", code)) and int(high[1]) > HIGH:
            found.append(f"{name} is {high[1]} high, and {HIGH} is the most: show less")
    # A color as #hex or rgb(). "#part-1" in side.js is a place on the page.
    if strange := sorted(set(re.findall(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b(?!-)|\b(?:rgb|hsl|oklch)a?\(", code))):
        found.append(f"{name} has colors of its own ({', '.join(strange[:4])}): use the names in engine/kit.js, which change between light and dark")
    if re.search(r"font-size|font-family", code):
        found.append(f"{name} sets its own type: the kit's labels are already readable on a phone")
    if re.search(r"<animate|@keyframes|\.animate\(|setTimeout|setInterval|requestAnimationFrame", code):
        found.append(f"{name} moves by itself: use the kit's motion, which pauses, waits off screen and respects reduced motion")
    if re.search(r"(?i)play again|replay", code):
        found.append(f"{name} has a replay button: the one process repeats by itself, and the rest don't need it")
    return found


def quoted(parts, typed):
    """The author's own messages are told in clean sentences, never quoted as typed."""
    body, typed = "\n".join(p for k, p in parts if k != "code"), f" {plain(typed)} "
    return [f"\"{q[:70]}\" is what you typed, word for word: tell it in a clean sentence" for q in re.findall(r'"([^"\n]+)"', body)
            if len(q.split()) >= 4 and f" {plain(q)} " in typed]


def leaked(text, terms):
    return [f"\"{t}\" is on the keep-out list in notes.md" for t in terms if f" {plain(t)} " in f" {plain(text)} "]


def finished(text, folder, private):
    """What can be read from the article itself, whoever wrote it and whenever."""
    parts, found = blocks(text), []
    words = len(re.sub(r"!\[.*?\]\(.*?\)", "", text, flags=re.S).split())
    if not WORDS[0] <= words <= WORDS[1]:
        found.append(f"{words} words, and it should be {WORDS[0]} to {WORDS[1]}")
    return found + language(parts) + show(parts, folder) + rhythm(parts, folder) + leaked(text, private)


def problems(text, folder, chosen, agreed, typed, private):
    found = []
    if title(text) != chosen:
        found.append(f"the title is \"{title(text)}\", and the author picked \"{chosen}\"")
    if headings(text) != agreed:
        found.append("the ## headings are not the ones the author agreed to, in that order: change them in headings.md and ask again")
    return found + finished(text, folder, private) + quoted(blocks(text), typed)

"""Gives the real judges what the author turned down, and the accepted article, and sees whether they can tell. `python3 tests/replay.py [style|story|ending]`, about a minute.

lines.tsv    for the style judge: may it stay, where it is (`in` the article, or put `after` a paragraph), what it is, the line
story.tsv    for the story judge: what is wrong with it, the paragraph it is put after, the passage. The first is the one the author found
endings.tsv  for the ending judge: does it do the job, what it is, the ending
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "engine"))
import judges
from state import plain

PER_ARTICLE = 3
TEXT = (HERE / "golden" / "draft.md").read_text().strip()


def rows(name):
    return [line.split("\t") for line in (HERE / name).read_text().splitlines()]


def told(passed, what):
    print(f"{'ok   ' if passed else 'WRONG'} {what}")
    return passed


def found(role, article, form):
    result = judges.session(f"# The article\n\n{judges.numbered(article)}\n\n# Your job\n\n{judges.brief(role)}", judges.shape(**form, findings=judges.many(judges.FINDING)))
    return [plain(f["quote"]) for f in result["findings"]]


def hit(quotes, line):
    return any(q and (q in plain(line) or plain(line) in q) for q in quotes)


def style(pool):
    all_of = rows("lines.tsv")
    bad, good = [r for r in all_of if r[0] == "no"], [r for r in all_of if r[0] == "yes"]
    if missing := [r[2] for r in good if plain(r[3]) not in plain(TEXT)]:
        raise SystemExit(f"not in the accepted article: {missing}")
    # A few at a time, spread out, so that the article stays an article.
    groups = [bad[n::-(-len(bad) // PER_ARTICLE)] for n in range(-(-len(bad) // PER_ARTICLE))]

    def article(group):
        parts = TEXT.split("\n\n")
        prose = [n for n, p in enumerate(parts) if len(p.split()) > 40 and p[0] not in "#|!*>"]
        for k, row in sorted(enumerate(group), reverse=True):
            parts.insert(prose[(k + 1) * len(prose) // (len(group) + 1)] + 1, row[3])
        return "\n\n".join(parts)

    quotes = list(pool.map(lambda g: found("style", article(g), {}), groups))
    return [told(any(hit(q, r[3]) for q, g in zip(quotes, groups, strict=True) if r in g), f"style, turned down: {r[2]}") for r in bad] + [
        told(not any(hit(q, r[3]) for q in quotes), f"style, loved: {r[2]}") for r in good]


def story(pool):
    all_of = rows("story.tsv")

    def article(row):
        parts = TEXT.split("\n\n")
        parts.insert(next(n for n, p in enumerate(parts) if p.startswith(row[1])) + 1, row[2])
        return "\n\n".join(parts)

    quotes = list(pool.map(lambda a: found("story", a, judges.STORY), [*map(article, all_of), TEXT]))
    return [told(hit(q, r[2]), f"story, {r[0]}: {r[2][:60]}...") for q, r in zip(quotes, all_of, strict=False)] + [told(len(quotes[-1]) < 3, f"story, the accepted article: {len(quotes[-1])} findings")]


def ending(_):
    all_of = [(yes, what, text.replace("\\n", "\n")) for yes, what, text in rows("endings.tsv")]
    kept = next(text for yes, _, text in all_of if yes == "yes")
    faults = judges.ending_faults(TEXT.removesuffix(kept).strip(), [text for _, _, text in all_of])
    return [told(bool(f["missing"]) == (yes == "no"), f"ending, {what}: {'; '.join(f['missing']) or 'does its job'}") for f, (yes, what, _) in zip(faults, all_of, strict=True)]


if __name__ == "__main__":
    parts = [p for p in (style, story, ending) if p.__name__ in (sys.argv[1:] or ("style", "story", "ending"))]
    with ThreadPoolExecutor(12) as pool, ThreadPoolExecutor(3) as outer:
        done = [r for part in outer.map(lambda p: p(pool), parts) for r in part]
    print(f"\n{sum(done)} of {len(done)}")
    sys.exit(not all(done))

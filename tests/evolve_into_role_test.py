"""The run engine, driven through its command line with a stand-in for `claude`.   python3 -I tests/evolve_into_role_test.py"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "evolve-into-role"
# Kills any line with SLOP, prefers the longer version, and records what it was sent.
FAKE = r'''#!/usr/bin/env python3
import json, pathlib, re, sys
prompt, schema = sys.stdin.read(), json.loads(sys.argv[sys.argv.index("--json-schema") + 1])
log = pathlib.Path(__file__).parent / "sent"
log.mkdir(exist_ok=True)
(log / f"{len(list(log.iterdir()))}-{id(prompt)}.txt").write_text(" ".join(sys.argv[1:]) + "\n" + prompt)
fields, out = schema["properties"], {}
lines = dict(re.findall(r"^(\d+)\. (.*)$", prompt.split("# The lines")[-1], re.M))
if "verdicts" in fields and "delete" not in fields:
    good, *bad = fields["verdicts"]["items"]["properties"]["verdict"]["enum"]
    asked = re.search(r"once each: ([\d, ]+)", prompt)[1].split(", ")
    out["verdicts"] = [{"line": int(n), "verdict": bad[0] if "SLOP" in lines[n] else good, "reason": "slop is routine here",
                        "fix": "[how many people?]" if "SLOP" in lines[n] else ""}
                       for n in asked]
elif "delete" in fields:
    out = {"verdicts": [], "delete": [int(n) for n, x in re.findall(r"^(\d+)\. (.*)$", prompt, re.M) if "TINY" in x]}
elif "picks" in fields:
    groups = re.split(r"^Group (\d+)$", prompt, flags=re.M)[1:]
    out["picks"] = [{"group": int(g), "choice": max(re.findall(r"^([A-J])\. (.*)$", x, re.M), key=lambda o: len(o[1]))[0], "reason": ""}
                    for g, x in zip(groups[::2], groups[1::2])]
elif "impresses" in fields:
    out = {"impresses": [{"what": "a shipped thing"}], "takes_for_granted": [], "sounds_desperate": []}
elif "missing" in fields:
    out = {"lines": [], "padding": [], "missing": []}
elif "phrases" in fields:
    out["phrases"] = [{"line": int(n), "phrase": "ROUTINE", "who": "anyone", "fix": "leave it out"} for n in re.findall(r"^(\d+)\. .*ROUTINE", prompt, re.M)]
elif "answers" in fields:
    asked = re.findall(r"^(\d+)\. On the line", prompt, re.M)
    out["answers"] = [{"question": int(n), "status": "known", "answer": "it was 7 people", "source": "profile.md:1"} for n in asked]
elif "lost" in fields:
    pairs = re.findall(r"^Pair (\d+)\nold: (.*)\nnew: (.*)$", prompt, re.M)
    out["lost"] = [{"pair": int(n), "fact": "METHOD"} for n, old, new in pairs if "METHOD" in old and "METHOD" not in new]
elif "guessed_title" in fields:
    out = {"findings": [], "guessed_title": "x", "leave_alone": [], "opening_question": "x"}
else:
    owed = pathlib.Path(__file__).parent / "owed"
    findings = [{"line": 1, "what": "a claim grew", "fix": "undo it", "required": True}] if owed.exists() else []
    out = {"findings": [*findings, {"line": 1, "what": "a small thing", "fix": "look", "required": False}], "skim": ""}
print(json.dumps({"structured_output": out}))
'''
STRONG = "Built a model that predicted Alzheimer's three years ahead, matching a published team, for patients at a university hospital."
WEAK = "Built a model that predicted Alzheimer's for a university."


def page(*bullets, summary="An engineer who ships."):
    items = "".join(f"<li><span>&#8226; </span>{x}</li>" for x in bullets)
    return (f'<h2>Summary</h2><p class="summary">{summary}</p><h2>Experience</h2><div class="job"><span class="job-title org">Acme</span>'
            f"<ul>{items}</ul></div><h2>Education</h2>")


class Engine(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.resume = self.root / "resume"
        shutil.copytree(SKILL, self.resume / "skills/evolve-into-role", ignore=shutil.ignore_patterns("__pycache__"))
        fake = self.root / "bin/claude"
        fake.parent.mkdir()
        fake.write_text(FAKE)
        fake.chmod(0o755)
        self.run_dir = self.resume / "runs/New"
        for name, text in {"content.md": "## bullets\n\n## variant New\nbullets: \n## end\n", "skill-library.md": "", "audit.mjs": "New.html",
                           "profile.md": 'Never weaker: "keep my tiny line, I like it" (2026-12-28)', "Base.html": page(STRONG)}.items():
            (self.resume / name).write_text(text)
        self.check("start", "New", "Base", "fix")
        self.put("posting.txt", "title: Applied Engineer\nurl: x\nfetched: 2026-12-28\nstatus: open\ncandidate: founder\ncard: senior applied AI\n\n"
                 "Applied Engineer. We value shipped systems. " + "word " * 90)
        self.put("names-list.txt", "Acme: employer")
        self.put("rulings.txt", "Say nothing untrue.")
        self.put("voice-card.md", "## Reader\nx\n## Values\n" + "".join(f'{n}. topic {n} | "shipped systems"\n' for n in range(1, 6))
                 + "".join(f"## {h}\nx\n" for h in ("Language", "Depth", "Junior tells", "Level")))

    def put(self, file, text):
        (self.run_dir / file).write_text(text)

    def rebase(self, html):
        self.check("stop", "a new base")
        (self.resume / "Base.html").write_text(html)
        (self.run_dir / "base.html").unlink()
        self.check("start", "New", "Base", "fix")

    def text(self, file):
        return (self.run_dir / file).read_text()

    def check(self, *args, stdin="", ok=True, session=""):
        env = {"PATH": f"{self.root / 'bin'}:{Path(sys.executable).parent}:/usr/bin:/bin", "HOME": str(self.root)}
        if session:
            env["CLAUDE_CODE_SESSION_ID"] = session
        done = subprocess.run([sys.executable, "-I", str(self.resume / "skills/evolve-into-role/check.py"), *args], input=stdin, env=env,
                              capture_output=True, text=True, check=False)
        if ok is not None:
            self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def test_the_candidate_s_own_banned_wording_replaces_the_example(self):
        (self.resume / "New.html").write_text(page("Moved 3 pull requests for Initech."))
        self.assertIn("No pull request counts", self.check("build", ok=False))
        (self.resume / "banned.tsv").write_text("page\tInitech\tNot to be named.\n")
        said = self.check("build", ok=False)
        self.assertNotIn("No pull request counts", said)
        self.assertIn('banned in the page: "Initech". Not to be named.', said)

    def judged(self, *bullets, **kw):
        (self.resume / "New.html").write_text(page(*bullets, **kw))
        self.check("judge", "bar")
        self.check("judge", "page")
        return self.check("next")

    def sent(self):
        return [p.read_text() for p in (self.root / "bin/sent").iterdir()]

    def test_a_judge_cannot_run_before_its_step(self):
        self.assertIn("Step 02-voice-card comes first", self.check("judge", "page", ok=False))

    def test_a_value_must_quote_the_posting(self):
        self.put("voice-card.md", (self.run_dir / "voice-card.md").read_text().replace('1. topic 1 | "shipped systems"', '1. topic 1 | "invented words"'))
        self.assertIn('"topic 1" is not tied to words in the posting', self.check("next"))

    def test_a_weaker_replacement_is_sent_back(self):
        self.assertIn("compare: weaker", self.judged(WEAK))

    def test_the_base_line_put_back_is_clean(self):
        self.assertIn("step 08-cold-review", self.judged(STRONG))

    def test_a_new_small_line_needs_the_candidates_words(self):
        out = self.judged(STRONG, "TINY cut one step from a planned product after a test showed that it was not needed.")
        found = re.search(r"(\w{6}) significance: too small", out)[1]
        self.put("answers.tsv", f'{found}\tdeclined\tI like it\t"We value shipped systems"\n')
        self.assertIn("only the candidate can", self.check("next"))
        self.put("answers.tsv", f'{found}\tkept\this choice\t"words the candidate never said"\n')
        self.assertIn("not in profile.md", self.check("next"))
        self.put("answers.tsv", f'{found}\tkept\this choice\t"keep my tiny line, I like it"\n')
        self.assertIn("step 08-cold-review", self.check("next"))

    def test_a_base_line_stays_whatever_the_hirer_thinks(self):
        self.rebase(page(STRONG + " SLOP"))
        out = self.judged(STRONG + " SLOP")
        self.assertNotIn("hirer:", out)
        self.assertIn("interrogator:", out)

    def test_a_dropped_base_line_needs_a_reason(self):
        self.assertIn("dropped: gone", self.judged("Wrote unrelated tooling in Rust for embedded thermostats.", "Ran payroll quarterly."))

    def test_a_reworded_line_is_judged_again_and_the_old_ones_are_not(self):
        self.judged(STRONG)
        before = len(self.sent())
        (self.resume / "New.html").write_text(page(STRONG, "Shipped a second thing that hospitals use daily."))
        self.assertIn("Not judged by hirer", self.check("next"))
        self.check("judge", "page")
        again = [x for x in self.sent() if "once each: 3." in x]
        self.assertEqual(len(again), 6)
        self.assertGreater(len(self.sent()), before)

    def test_judges_get_a_clean_session_and_no_reason(self):
        self.judged(STRONG)
        for text in self.sent():
            self.assertIn("--safe-mode", text.split("\n")[0])
            self.assertNotIn("Never weaker", text)

    def test_the_summary_needs_three_versions(self):
        (self.resume / "New.html").write_text(page(STRONG, summary="A new and untested summary."))
        self.check("judge", "bar")
        self.assertIn("The summary was not the readers' choice", self.check("judge", "page", ok=False))
        self.put("summaries.txt", "A new and untested summary.\n")
        self.assertIn("at least three", self.check("judge", "summary", ok=False))

    def test_readers_never_see_a_summary_that_takes_two_reads(self):
        (self.resume / "New.html").write_text(page(STRONG, summary="One plain summary."))
        self.check("judge", "bar")
        self.put("summaries.txt", "One plain summary.\nA second plain summary.\nA longer summary that is full of SLOP.\n")
        self.assertIn("clarity: reread", self.check("judge", "summary", ok=False))
        self.assertFalse([x for x in self.sent() if "Group 1" in x])
        self.put("summaries.txt", "One plain summary.\nA second plain summary.\nA third and much longer plain summary.\n")
        self.check("judge", "summary")
        self.assertTrue([x for x in self.sent() if "Group 1" in x])

    def test_candidates_stop_at_the_hirer(self):
        self.check("start", "New", "Base", "grow")
        self.check("judge", "bar")
        self.put("candidates.tsv", "bad\ttopic 1\tSLOP line\ngood\ttopic 2\tA strong line\n")
        self.check("judge", "candidates")
        self.assertFalse([x for x in self.sent() if "skeptical staff engineer" in x and re.search(r"once each: 1\b", x)])
        self.assertIn("good passed and is not in the library", self.check("next"))

    def test_stop_hook_blocks_until_it_is_stuck_or_asking(self):
        def stop(message="done"):
            out = self.check("hook", stdin=json.dumps({"last_assistant_message": message, "stop_hook_active": True}))
            return '"decision": "block"' in out
        self.assertFalse(stop("Which one?"))
        self.assertEqual([stop() for _ in range(4)], [True, True, True, False])

    def test_a_broken_stop_hook_blocks_three_times_and_the_guard_never(self):
        command = [sys.executable, "-I", str(self.resume / "skills/evolve-into-role/check.py"), "hook"]
        codes = [subprocess.run(command, input="not json", capture_output=True, text=True, check=False).returncode for _ in range(4)]
        self.assertEqual(codes, [2, 2, 2, 1])
        self.assertNotIn("deny", self.check("guard", stdin="{}"))

    def test_another_posting_starts_the_judging_over(self):
        self.judged(STRONG)
        self.put("posting.txt", self.text("posting.txt") + "And something new.")
        self.assertIn("No bar yet", self.check("next"))

    def test_a_new_line_the_hirer_kills_does_not_hide_behind_the_line_it_replaced(self):
        out = self.judged(STRONG + " It is SLOP, and much longer than the line that it replaced.")
        self.assertNotIn("compare: weaker", out)
        self.assertIn("hirer: routine", out)

    def test_judging_again_does_not_clear_what_the_master_asked_for(self):
        self.judged(STRONG)
        self.check("judge", "cold")
        self.check("judge", "cold")
        (self.root / "bin/owed").write_text("")
        self.check("judge", "master")
        (self.root / "bin/owed").unlink()
        self.check("judge", "master")
        self.assertIn("a claim grew", self.check("next"))

    def test_the_master_is_shown_the_answer_on_a_finished_line(self):
        self.rebase(page(STRONG + " SLOP"))
        self.judged(STRONG + " SLOP")
        engine = self.resume / "skills/evolve-into-role/engine"
        code = (f"import sys; sys.path.insert(0, {str(engine)!r})\nimport state, findings\nrun = state.Run('New')\n"
                "print(*[f.id for f in findings.page_findings(run) if f.standing], *[f.id for f in findings.page_findings(run) if not f.standing])")
        done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True)
        self.put("answers.tsv", "".join(f'{i}\tkept\tHIS OWN ANSWER\t"keep my tiny line, I like it"\n' for i in done.stdout.split()))
        self.check("judge", "cold")
        self.check("judge", "cold")
        self.check("judge", "master")
        shown = next(x for x in self.sent() if "Findings, and what was done" in x)
        self.assertIn("HIS OWN ANSWER", shown)
        self.assertNotIn("the line stands on the base resume, and", shown)

    def test_a_lost_fact_is_sent_back_even_when_readers_like_the_new_line_better(self):
        self.rebase(page(STRONG + " Tuned with METHOD."))
        out = self.judged(STRONG + " It was tested on 333 patients who had never been seen before.")
        self.assertNotIn("compare: weaker", out)
        self.assertIn("the line it replaced also said: METHOD", out)

    def test_a_trim_is_owed_on_a_finished_line_too(self):
        self.rebase(page(STRONG + " SLOP"))
        out = self.judged(STRONG + " SLOP")
        self.assertIn("brevity: trim", out)
        self.assertNotIn("hirer: routine", out)

    def test_a_routine_step_is_sent_back_even_on_a_finished_line(self):
        self.rebase(page(STRONG + " ROUTINE"))
        self.assertIn('"ROUTINE" makes the candidate look junior', self.judged(STRONG + " ROUTINE"))

    def test_a_question_is_looked_up_before_it_is_waived(self):
        self.rebase(page(STRONG + " SLOP"))
        self.assertIn("it was 7 people (profile.md:1)", self.judged(STRONG + " SLOP"))

    def test_a_changed_brief_is_asked_again(self):
        self.judged(STRONG)
        brief = self.resume / "skills/evolve-into-role/judges/brevity.md"
        brief.write_text(brief.read_text() + "One more rule.")
        self.assertIn("Not judged by brevity", self.check("next"))

    def test_one_verb_opens_three_bullets_at_most(self):
        lines = [f"Built thing number {n}, which people use." for n in range(4)]
        self.rebase(page(*lines))
        (self.resume / "New.html").write_text(page(*lines))
        self.check("judge", "bar")
        self.assertIn('4 bullets open with "Built"', self.check("next"))

    def test_a_bullet_over_the_word_limit_stops_the_build(self):
        long = "Raised " + "one more thing " * 12
        self.rebase(page(STRONG))
        (self.resume / "New.html").write_text(page(long))
        self.check("judge", "bar")
        self.assertIn("37 words, 35 at most", self.check("next"))

    def test_word_variety_is_read_before_the_end_and_optional_findings_are_shown(self):
        self.judged(STRONG)
        self.check("judge", "cold")
        self.check("judge", "cold")
        self.check("judge", "master")
        shown = self.check("next")
        self.assertIn("optional: a small thing", shown)
        self.put("answers.tsv", re.search(r"(\w{6}) master: optional", shown)[1] + "\tnoted\tthe candidate likes it so")
        self.assertIn("The variety auditor has not seen", self.check("next"))
        self.check("judge", "variety")
        self.assertNotIn("The variety auditor has not seen", self.check("next"))

    def test_no_quote_settles_a_choppy_line_only_a_better_one_or_two_failed_rewrites(self):
        self.judged(STRONG)
        self.check("judge", "cold")
        self.check("judge", "cold")
        self.check("judge", "master")
        noted = re.search(r"(\w{6}) master: optional", self.check("next"))[1] + "\tnoted\tthe candidate likes it so\n"
        self.put("answers.tsv", noted)
        (self.root / "bin/owed").write_text("")
        self.check("judge", "variety")
        (self.root / "bin/owed").unlink()
        found = re.search(r"(\w{6}) variety: owed", self.check("next"))[1]
        for action in ("declined", "kept", "tried"):
            self.put("answers.tsv", noted + f'{found}\t{action}\tno room to change it\t"keep my tiny line, I like it"\n')
            self.assertIn("0 of 2 rewrites have failed", self.check("next"))
        for left, rewrite in ((1, "An engineer who ships often."), (0, "An engineer who always ships.")):
            session = {"job": None, "lines": [rewrite], "result": {"verdicts": [{"line": 1, "verdict": "reread", "reason": "", "fix": ""}]}}
            (self.run_dir / f"raw/{time.time_ns()}-clarity.json").write_text(json.dumps({k: v for k, v in session.items() if v}))
            shown = self.check("next")
            self.assertIn("1 of 2 rewrites have failed", shown) if left else self.assertNotIn(found, shown)

    def test_a_dropped_intro_or_award_is_reported_and_a_question_does_not_settle_it(self):
        award = '<h2>Awards</h2><p class="edu">First place</p><h2>End</h2>'
        self.rebase(page(STRONG).replace("<ul>", '<p class="job-scope">Ten people.</p><ul>') + award)
        out = self.judged(STRONG)
        self.assertIn('["Ten people."]', out)
        found = re.search(r'(\w{6}) dropped: .*First place', out)[1]
        self.put("answers.tsv", f"{found}\tasked\tOK to drop?\n")
        self.assertIn(f"{found}: `asked` does not settle", self.check("next"))

    def test_the_plain_theme_can_be_the_base(self):
        plain = page(STRONG).replace('class="job-title org"', 'class="job-title"><span class="org"')
        self.rebase(plain)
        self.assertIn("compare: weaker", self.judged(WEAK))

    def test_a_short_keyword_row_is_reported(self):
        self.put("keywords.tsv", "keyword\tposting\tlibrary\tpage\nPython\trequired\n")
        (self.resume / "New.html").write_text(page(STRONG))
        self.check("judge", "bar")
        self.assertIn('"Python" needs keyword', self.check("next"))

    def test_a_skill_is_a_bare_keyword(self):
        skills = '<p class="skill">Data: {}</p>'
        for terms, bad in (("PostgreSQL with pgvector, Docker", "PostgreSQL with pgvector"), ("Metrics (hit rate, MRR), SQL", "Metrics (hit rate, MRR)")):
            (self.resume / "New.html").write_text(page(STRONG) + skills.format(terms))
            self.assertIn(f'skill "{bad}" is qualified', self.check(ok=False))
        (self.resume / "New.html").write_text(page(STRONG) + skills.format("PostgreSQL, pgvector, LLM-as-judge"))
        self.assertIn("build check passed", self.check())

    def test_a_killed_bullet_returns_only_when_the_candidate_clears_it(self):
        (self.resume / "evidence").mkdir()
        (self.resume / "evidence/2026-retired.md").write_text("- `old` (routine: anyone does it)\n")
        (self.resume / "New.html").write_text(page(STRONG))
        content = "## bullets\n### old\n<!-- for: x | shows: y | status: ready | audited 2026-12-28{} -->\nx\n## variant New\nbullets: old\n## end\n"
        (self.resume / "content.md").write_text(content.format(""))
        self.assertIn("old was killed", self.check(ok=False))
        (self.resume / "content.md").write_text(content.format(" | cleared 2026-12-28"))
        self.assertIn("build check passed", self.check())

    def test_reopening_a_run_remembers_what_it_changed(self):
        (self.resume / "New.html").write_text(page(STRONG))
        (self.resume / "Base.html").write_text("changed")
        self.check("start", "New", "Base", "fix")
        self.assertIn("Base.html changed since this run started", self.check(ok=False))

    def test_the_bar_is_written_without_the_candidates_proof(self):
        (self.resume / "term-pool/roles").mkdir(parents=True)
        (self.resume / "term-pool/roles/x.md").write_text("| 1 | Evals | 8 | 73% | core | OurProduct |\n")
        self.put("posting.txt", self.text("posting.txt").replace("card:", "market: x\ncard:"))
        self.check("judge", "bar")
        self.assertIn("Evals: 73%", self.sent()[0])
        self.assertNotIn("OurProduct", self.sent()[0])

    def two_runs(self):
        (self.resume / "New.html").write_text(page(STRONG))
        (self.resume / "Other.html").write_text(page(STRONG))
        self.check("stop", "make room")
        self.check("start", "New", "Base", "fix", session="one")
        self.check("start", "Other", "Base", "fix", session="two")

    def test_each_session_has_its_own_run(self):
        self.two_runs()
        self.assertEqual([self.check("name", session=s).strip() for s in ("one", "two", "three")], ["New", "Other", ""])
        self.assertIn("Other: step 01-gather", self.check("next", session="two"))
        self.assertIn("New (this session)\nOther", self.check("runs", session="one"))
        self.check("stop", "enough", session="one")
        self.assertEqual([self.check("name", session=s).strip() for s in ("one", "two")], ["", "Other"])

    def test_hooks_act_only_on_the_run_their_session_holds(self):
        self.two_runs()
        write = {"tool_name": "Write", "tool_input": {"file_path": str(self.run_dir / "bar.md")}}
        for session, name in (("one", "New"), ("two", "Other"), ("three", "")):
            said = self.check("hook", stdin=json.dumps({"session_id": session, "last_assistant_message": "done"}))
            self.assertIn(f"{name} is at step", said) if name else self.assertEqual(said, "")
            self.assertEqual("deny" in self.check("guard", stdin=json.dumps({"session_id": session, **write})), bool(name))

    def test_another_runs_page_may_change_and_no_other(self):
        self.two_runs()
        (self.resume / "New.html").write_text(page(WEAK))
        self.assertIn("build check passed", self.check(session="two"))
        self.check("stop", "enough", session="one")
        self.assertIn("build check passed", self.check(session="two"))
        (self.resume / "New.html").write_text(page(STRONG, WEAK))
        self.assertIn("New.html changed since this run started", self.check(session="two", ok=False))

    def test_a_shared_change_names_the_runs_that_may_have_made_it(self):
        self.two_runs()
        (self.resume / "Base.html").write_text("changed")
        self.assertIn("one of these did: New", self.check(session="two", ok=False))

    def test_a_run_moves_to_the_session_that_reopens_it(self):
        self.two_runs()
        (self.resume / "Base.html").write_text("changed")
        self.assertIn("no longer holds it", self.check("start", "New", "Base", "fix", session="three"))
        self.assertEqual([self.check("name", session=s).strip() for s in ("one", "three")], ["", "New"])
        self.assertIn("Base.html changed since this run started", self.check(session="three", ok=False))

    def test_a_bullet_another_run_is_still_adding_is_not_this_runs_problem(self):
        self.two_runs()
        (self.resume / "content.md").write_text("## bullets\n### fresh\nx\n## end\n")
        engine = self.resume / "skills/evolve-into-role/engine"
        code = (f"import sys; sys.path.insert(0, {str(engine)!r})\nimport checks, state\n"
                "print(*[len(checks.library_problems(r)) for r in (state.Run('New'), state.Run('Other'))])")
        for file, want in (("", "2 2"), ("fresh\ttopic\tx\n", "2 0")):
            self.put("candidates.tsv", file)
            done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True)
            self.assertEqual(done.stdout.strip(), want)

    def test_guard(self):
        raw = str(self.run_dir / "raw/1-hirer.json")
        denied = [("Write", {"file_path": raw}), ("Bash", {"command": f"rm {raw}"}), ("Bash", {"command": "echo x | claude --model opus -p"}),
                  ("Agent", {"prompt": "You are the hirer. Rule on these lines."})]
        allowed = [("Write", {"file_path": str(self.run_dir / "answers.tsv")}), ("Bash", {"command": f"cat {raw}"}),
                   ("Agent", {"prompt": "Read GENERATE.md. An audit follows."}), ("Agent", {"prompt": "Look up the length of resumes."})]
        for calls, want in ((denied, True), (allowed, False)):
            for tool, given in calls:
                out = self.check("guard", stdin=json.dumps({"tool_name": tool, "tool_input": given}))
                self.assertEqual("deny" in out, want, (tool, given))


if __name__ == "__main__":
    # Every test has its own folder, so they run side by side.
    tests = list(unittest.defaultTestLoader.loadTestsFromTestCase(Engine))
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda test: test.run(), tests))
    broken = [text for r in results for _, text in (*r.failures, *r.errors)]
    sys.stdout.write("\n".join([*broken, f"{len(tests) - len(broken)} of {len(tests)} passed"]) + "\n")
    sys.exit(bool(broken))

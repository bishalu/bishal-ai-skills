## 7. Judge the page

**Done when** every line has every verdict, and every finding is settled.

`check.py judge page` sends each line to the hirer, interrogator, vagueness, clarity, brevity and facts, and has two blind panels vote on its size and on whether each changed line is
as strong as the one it replaced. A clean reader lists every fact a changed line lost, and another every routine step told as an achievement. Only lines not yet judged go out. Read the open ones with `check.py findings`. Settle each:

- **Change the line.** Rewrite once to satisfy everyone, from the evidence and inside `rulings.txt`; build, and judge again. Hold the old line beside the new one
  and carry over every name, number and method. When vagueness and brevity pull apart, keep the fact and cut words. When clarity and brevity do, two plain sentences beat one packed one. A brevity `trim` keeps every fact: use it, or answer it. A shorter line must not claim more: dropping "on 58 questions" can turn a small result into a large one.
- **Take it off.** What the hirer kills goes, unless it stood word for word on the base resume. A base line you leave off needs a `declined` with its reason.
- **Answer it** in `answers.tsv`: ID, action, reason, `"quote"`, tab-separated.
  - `declined`: the quote is the ruling, fact or posting line that answers it.
  - `asked`: the reason is a question for the candidate, ending in "?". Not for facts.
  - `kept`: the quote is the candidate's own words in `profile.md`. The only answer to facts, a hirer's kill, a weaker line or one too small.

A line that stood on the base resume needs no answer to matters of taste, but a brevity `trim` is not one. When a judge asks for a fact about such a line, a clean
session searches the notes first. What the notes know comes back as a finding to use; what nobody wrote down goes to the candidate at `finish`.

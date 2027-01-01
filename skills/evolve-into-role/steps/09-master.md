## 9. Master audit

**Done when** the master auditor owes nothing. The words are then final.

`check.py judge master` checks every finding against what was done about it. Fix what it says is owed, or answer it in `answers.tsv` like any finding. A changed word goes back
through step 7 first, and `check.py next` will say so.

Optional findings from this and the later auditors are settled too: do them, or answer `noted` with why not.

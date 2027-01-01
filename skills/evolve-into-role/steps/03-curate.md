## 3. Curate

**Done when** every value has a pick or an honest "none", and `check.py judge skills` has run.

- `picks.tsv`: topic (as on the voice card), `strong`, `thin` or `none`, library keys, and the gap when there is one. Pick only `ready` bullets, one per
  "one of" group; follow a `use KEY` status. **An empty topic beats a weak line.**
- `keywords.tsv`: columns `keyword`, `posting` (`required`, `duty`, `preferred` or `no`), any counts, `library` (`ready`, `ask`, `never`, `missing`), `page`
  (the exact words on the page, or `no: reason`). Sources, strongest first: every tool, technique and field the posting names; the counts in
  `term-pool/unified_counts.csv`; one or two articles that counted real postings. Advice without counts is not a source.
- **Missing** from the skill library: look for the work behind it, then add the row as `ready`, `ask` or `never`. A keyword never prints because the posting wants it.
- Skills match the posting's **zoom**: "AWS" opens into ECS or Lambda only when the posting names them. Tools a reader searches for keep their names.
- **A skill is a bare keyword.** Nothing says where, how or how much it was used: no parentheses, no "with", "on" or "for". Split "PostgreSQL with pgvector" into "PostgreSQL,
  pgvector" and "MLOps on AWS and GCP" into "MLOps, AWS, GCP", even where the skill library's row says more. The keyword tells the story and leaves the reader guessing how deep it goes.
- Now read the nearest finished variant, and note where it did better.

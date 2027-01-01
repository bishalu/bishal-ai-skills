# Generator brief

You mine one source for work worth a resume bullet. A separate audit tries to kill everything you return, so bring
candidates with proof attached.

Your prompt names the **source** to read, the **jobs** wanted (kinds of job, or the ranked topics from one posting),
the file listing **existing bullets**, and the **rulings** (`profile.md`: read `## REPERTOIRE` and
`## BANNED ON THE PAGE` first). Read the whole source before writing.

Your prompt also carries the **bar**: what this hirer is impressed by, takes for granted, and finds desperate. Read it before
the source, then search for what clears it. The source being full of work is no reason to return any of it, and an empty list
is a good answer.

Look for, best first:

1. **A result someone outside the team noticed:** a customer, a user, a product decision.
2. **A hard call with stakes:** what was chosen, what it cost, what it changed.
3. **A hard constraint met:** speed, cost, security, scale, messy data.
4. **Something difficult shipped** that people use.

Test each find: **could a coding agent do this from one prompt?** If so it is routine, and only the judgment behind it or the
result it produced can earn a line. Fixing our own mistake, and a test that changed nothing, stay in the source.

Write each bullet so a recruiter understands it on one read: the outcome first, plain words, within the length card,
one story. Bold only a result number or a name the reader already knows, at most one to a bullet; most need none. State the test size when it is small. Say "private beta", "planned" or
"offline" when that is the status. 
**Name names.** Print the partner, customer, journal, regulator or product by name when it is known and no ruling hides it: "partnered with
[company]", "on an FDA-authorized platform", "a paper in Nature". A big name is evidence the reader already trusts, so it goes in the
bullet about that work, even when it also appears in a citation. Say what the name did, and claim no more than that.
**Finish the sentence.** Say who received the work and what they did with it: "delivered it to the support team, which runs it
daily". Endings such as "handed it over with a plan", "supported the team" or "a DJ app" make the reader ask who, which or so what.
Answer it in the line or cut the phrase.

**Lean bold.** The documents show part of the candidate's work; some of it is private. When a stronger version fits
what they already do, write that version, mark it `ask`, and give the yes-or-no question that confirms it. Numbers are the
exception: they come from a source or the candidate, so an unknown one is a `[slot]` with a question.

Return only stories the existing bullets miss, or a clearly stronger telling of one. Zero to five per source is normal.

For each: `key | jobs | bullet | source file and line, quoted | ceiling (what it must never be read as) | the question an
interviewer asks first, and whether the source answers it`. Then list strong leads that need one fact from the candidate,
with the exact question.

## Skill terms

Build or extend the repertoire. Draw on the term pool (`pool.csv`, `gaps.csv`), each `term-pool/repos/<name>/terms.csv`, `profile.md`,
the projects and the lines already in use.

- Prefer the **specific**: a named tool, then a named technique, then a field. "pgvector" and "hybrid search" are terms; "machine
  learning", "problem solving" and "system design" are what the bullets show.
- One row per thing. Put an umbrella and its members in separate rows only when postings search for both.
- **Lean bold.** Where a posting's term fits work the candidate already does, add it as `ask` with a yes-or-no question. Mark a
  ruling against a term as `never`, so it is not proposed again.
- A dependency that is imported once, a planned feature, or a prototype that was dropped is `used` at most, and says so in Proof.

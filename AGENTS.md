# AGENTS.md

Skills by Bishal Upadhyaya, one folder each under `skills/`. [README.md](README.md) says what each one does, and
`skills/NAME/README.md` is its tutorial.

| Do | Run |
|---|---|
| Installer tests | `python3 -I tests/install_test.py` |
| `evolve-into-role` tests | `python3 -I tests/evolve_into_role_test.py` |
| `chat-to-blog` tests (macOS with Google Chrome) | `python3 -I skills/chat-to-blog/tests/test_rules.py` |
| Lint | `uvx ruff@0.17.6 check --isolated --select E9,F,B .` |

- This repo is the public copy. Never add anyone's resume, rulings, chats or unpublished work. `skills/evolve-into-role/banned.tsv` holds made-up
  examples only: the real list stays in the candidate's own `resume/banned.tsv`.
- Only skills the owner wrote and relies on go here. New ones start in [rnd-skills](https://github.com/bishalu/rnd-skills), and each needs a tutorial before it moves.
- `skills/chat-to-blog/tests/golden/` is a made-up article. Keep it made up.
- No test calls a model. The suites put a stand-in for `claude` on the path.
- A skill's folder name, its `name:` and the path in its hooks have to match.
- Never run `install.sh` against your own home folder to test it. The tests use a throwaway one.

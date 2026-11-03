# CONTRIBUTING

Three people work in this repo: Harsh (owner), Nikhil, Ishita. Read `PROJECT_BRIEF.md`, `SPEC.md` and your own file in `docs/team/` first.

## Rules

1. Never commit directly to `main`. Work on your own branch named `<name>/<topic>`, for example `nikhil/emulator` or `ishita/tasks`.
2. One card per branch and one pull request (PR) per card. Keep PRs small.
3. Before opening a PR run `make lint && make test`. Paste the result in the PR description. Do not open a PR with failing tests.
4. Harsh reviews and merges. Do not merge your own PR.
5. No secrets in the repo. API keys stay in environment variables or an untracked `.env`. Only Harsh needs LLM keys.
6. Do not change `SPEC.md`, `PROJECT_BRIEF.md` or `SPRINT.md` yourself. If you think the spec is wrong, write it in your log file and tell Harsh.
7. Do not add features or policies that are not in `SPEC.md`. Ideas go in your log under "Ideas".
8. After each session, add an entry to your own log file `docs/team/<name>_log.md`: what you did, what checks you ran, what is left, and what you need from someone. Harsh copies the important parts into `SPRINT.md`.
9. If you use Claude Code, `CLAUDE.md` applies to you too. Start with: "I am <name>. Read docs/team/<NAME>.md and do my first card."

## Git workflow

```
git switch main && git pull
git switch -c nikhil/emulator
# work, then
git add -A && git commit -m "emulator: add instance model and T1-T3 tests"
git push -u origin nikhil/emulator
# open a pull request on GitHub into main, and ask Harsh to review
```

Before opening the PR, bring your branch up to date: `git pull origin main` (fix conflicts if any), then re-run the tests.

## Commit messages

Start with the area, then what changed: `emulator: ...`, `tasks: ...`, `docs: ...`, `policies: ...`.

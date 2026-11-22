### 2026-11-22, card IS-01, Ishita
- Done: Repeated the setup from a copied fresh clone and clarified `README.md` with prerequisites, setup commands, checks, smoke-output location, and the fact that no API key is needed.
- Checks run and results: `make setup` completed; `make lint` passed; `make test` passed (115 tests); `make mcp-smoke` passed (12/12 tools across 5 servers).
- Files changed: `README.md`, `docs/team/ishita_log.md`.
- Surprises or problems: Git's default local clone mode failed on this Windows filesystem because hard links were unsupported; retrying with `git clone --no-local` succeeded. Setup emitted a setuptools deprecation warning about the license table, but did not fail.
- Handoff: IS-01 is complete on `ishita/fresh-tasks`; Harsh should review the README change before merging. The pre-existing untracked `paper/` directory was left untouched.
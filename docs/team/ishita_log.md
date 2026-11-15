### 2026-11-11, card IS-01, Ishita
- Done: Cloned the repository into a separate empty directory and followed the README. Added setup and validation instructions, including the GNU Make prerequisite and the Windows installation hint.
- Checks run and results: After installing GNU Make and running `make setup`, `make lint` passed, `make test` passed with 115 tests, and `make mcp-smoke` passed with 12/12 tools across 5 servers.
- Files changed: `README.md`, `docs/team/ishita_log.md`.
- Surprises or problems: The original README had no setup commands. `make` was not initially available on Windows; the clean clone could not run the required targets until GNU Make was installed. Setuptools emitted a deprecation warning for the `project.license` table during setup, but installation succeeded.
- Handoff: IS-01 is complete on branch `ishita/fresh-clone`. Harsh should review the README change before merge. No code behavior was changed.
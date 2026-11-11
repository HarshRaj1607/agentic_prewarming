### 2026-11-11, card IS-05, Ishita
- Done: Added `paper/refs.bib` with 16 unique entries covering the papers named in `docs/novelty_check.md` and PROJECT_BRIEF.md section 5, including the previously unresolved Xanadu and TPDS 2023 entries.
- Checks run and results: Verified titles, authors, venues/years, DOI or arXiv links against official publisher, DOI, or arXiv records where available. No unresolved entries required a TODO placeholder.
- Files changed: `paper/refs.bib`, `docs/team/ishita_log.md`.
- Surprises or problems: The PASTE paper is cited by its arXiv record as `Parallelizing Tool Execution and LLM Generation for Low-Latency Agent Serving`; the short name PASTE is not used as the title there.
- Handoff: IS-05 is ready for review on branch `ishita/refs`.
### 2026-11-11, card IS-06, Ishita
- Done: Added a generic two-column LaTeX paper skeleton with all requested section headings, linked `paper/refs.bib`, and added a `make paper` target.
- Checks run and results: Installed MiKTeX, ran `make paper` successfully, and generated a two-page `paper/main.pdf` containing all requested headings and the bibliography.
- Files changed: `paper/main.tex`, `Makefile`, `.gitignore`, `docs/team/ishita_log.md`.
- Surprises or problems: No LaTeX compiler was initially installed. MiKTeX emitted its update-check warning and normal underfull-box warnings, but `make paper` exited 0.
- Handoff: IS-06 is ready for build validation on branch `ishita/paper-skeleton`, based on `origin/ishita/refs`.
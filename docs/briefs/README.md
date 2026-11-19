# Section briefs for the paper

One brief per paper section, so each writer knows what the section must do, which facts and numbers it may use, where each number comes from, and what it must not claim. The paper is not written yet; these briefs are the plan for it.

**How to use:** open the brief for your section, read it top to bottom, write the section within its page budget, and run `python scripts/check_brief_numbers.py docs/briefs/BRIEF_<name>.md` on any text you draft with sources named in backticks. Ask the person named in part 8 of the brief when a fact is marked "not verified".

## Target venue and rules

- **Venue:** CCGrid 2027. **Call for papers:** https://easychair.org/cfp/ccgrid27 (recorded in `docs/venues.md`).
- **Length:** at most 10 letter-size (8.5 x 11 inch) pages **including references, figures and tables**. **Template:** IEEE conference template.
- **Review:** **double-blind** ("All submissions must be double-blind").
- **Deadlines:** abstract 2026-11-24 AoE, paper 2026-12-01 AoE. Conference 2027-05-24 to 2027-05-27, Dallas-Fort Worth.
- **Verified:** the two constraints (10 pages including references; double-blind) and the dates were verified from the CFP page on 2026-11-19. **Harsh should recheck the CFP before submission**, in case it changes.
- **Paper text carries no author names, no repository link and no wording such as "our earlier work".** The briefs mention team members only because they are working documents; none of those names goes into the paper.

## Page budget

Body 8.75 pages plus about 1 page of references, so 9.75 of 10 pages; the title block and any floats count inside these budgets. Budgets are in the index. `paper/main.tex` still has the earlier skeleton order (Method, Experimental Setup, Results, Limitations, Related Work, Conclusion, `\nocite{*}`); this card did not change it.

## Index

| Section | Owner | Page budget | Brief | Status |
| --- | --- | --- | --- | --- |
| Abstract | Harsh | 0.2 | `BRIEF_abstract.md` | brief written 2026-11-19; text not started |
| I Introduction | Ma'am | 0.9 | `BRIEF_introduction.md` (PDF: `pdf/BRIEF_introduction.pdf`) | brief written; text not started |
| II Background | Ma'am with Ishita | 0.5 | `BRIEF_background.md` (PDF: `pdf/BRIEF_background.pdf`) | brief written; Ishita to verify facts |
| III Related Work | Ma'am; Ishita checks citations | 1.0 | `BRIEF_related_work.md` (PDF: `pdf/BRIEF_related_work.pdf`) | brief written; citation check open |
| IV Approach and policies | Harsh | 1.4 | `BRIEF_approach.md` | brief written; diagrams 1 and 2 are rough drafts |
| V Setup and Emulator | Nikhil | 1.25 | `BRIEF_setup_emulator.md` | corrected 2026-11-19; diagram 3 is a rough draft |
| VI Results | Harsh | 2.5 | `BRIEF_results.md` | brief written; LaTeX assets not compiled |
| VII Discussion and Limitations | Harsh | 0.75 | `BRIEF_discussion.md` | brief written |
| VIII Conclusion and Future Work | Harsh | 0.25 | `BRIEF_conclusion.md` | brief written |

## Assets

- LaTeX tables and figure for Results: `paper/generated/tab_verdicts.tex`, `tab_p95_cold.tex`, `tab_cost.tex`, `fig_cold_share.tex`. **They were not compiled** by the agent. Previews (matplotlib, not LaTeX) are in `paper/generated/preview/`.
- Diagrams (rough drafts, content checked, Nikhil restyles): `paper/generated/diagrams/system_overview`, `timeline_policies` (Approach brief) and `emulator_pipeline` (Setup brief), each as PDF and PNG.
- Make them again: `python scripts/make_preview_figures.py --run runs/e1v2 --out paper/generated/preview`, `python scripts/make_diagrams.py --out paper/generated/diagrams`, `python scripts/briefs_to_pdf.py docs/briefs/BRIEF_introduction.md docs/briefs/BRIEF_background.md docs/briefs/BRIEF_related_work.md --out docs/briefs/pdf`.

## Framing shared by all briefs

- Lead with cold starts and the cold-call share, with the pre-registered p95 verdict beside it.
- `plan_width` is the main policy; `plan_score` is a negative result; the SpecBox-style variants are descriptive stand-ins, not reproductions; no novelty claim over SpecBox.
- Every number comes from a repo file named in the brief; emulated results are labelled emulated; nothing is called validated.

## Not verified

The number checker confirms that a number appears in a named file, not that it is the right number for the sentence; briefs must still be read against their sources. The LaTeX assets were not compiled. Statements about prior work beyond `docs/prior_work_notes.md` and `paper/refs.bib` are marked "not verified, Ishita to check".

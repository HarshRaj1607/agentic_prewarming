# Section briefs for the paper

One brief per paper section, so each writer knows what the section must do, which facts and numbers it may use, where each number comes from, and what it must not claim. The paper is not written yet; these briefs are the plan for it. **Last updated 2026-11-19** (roles, second page budget, writing rules).

**How to use:** open the brief for your section, read it top to bottom, write the section within its page budget, and run `python scripts/check_brief_numbers.py docs/briefs/BRIEF_<name>.md` on any text you draft with sources named in backticks. Ask the person named in part 8 of the brief when a fact is marked "not verified".

## Status: venue open, two versions, first draft 2026-11-26

- **The venue is not chosen.** Ma'am said that once the paper is ready we can see where to submit. CCGrid 2027 stays an option (rules below).
- **First-draft deadline: 2026-11-26.** If CCGrid is chosen, its abstract deadline (2026-11-24) comes before this draft deadline, and its paper deadline is 2026-12-01.
- **Two versions are planned:** a 10-page version (the CCGrid rules) and a version of at most 6 pages that Ma'am wants. The 6-page version was reported by Harsh; it has not been seen in writing. **Not confirmed:** whether references count inside the 6 pages, whether the 6-page version must be anonymised, and whether the paper size is A4 or letter. The 6-page budget below assumes references count.
- Ma'am wants a plagiarism check and an AI-content check once the draft is ready (reported by Harsh). See "Writing rules".

## Option: CCGrid 2027, rules

- **Venue:** CCGrid 2027. **Call for papers:** https://easychair.org/cfp/ccgrid27 (recorded in `docs/venues.md`).
- **Length:** at most 10 letter-size (8.5 x 11 inch) pages **including references, figures and tables**. **Template:** IEEE conference template.
- **Review:** **double-blind** ("All submissions must be double-blind").
- **Deadlines:** abstract 2026-11-24 AoE, paper 2026-12-01 AoE. Conference 2027-05-24 to 2027-05-27, Dallas-Fort Worth.
- **Verified:** the two constraints (10 pages including references; double-blind) and the dates were verified from the CFP page on 2026-11-19. **Harsh should recheck the CFP before submission**, in case it changes.
- **Double-blind rule (applies if the venue requires it; confirm for each venue):** the paper text carries no author names, no repository link and no wording such as "our earlier work". The briefs mention team members only because they are working documents; none of those names goes into the paper.

## Writing rules

1. **Write in your own words, from the briefs.** The briefs are for facts, numbers and source files. Do not paste text from a brief into the paper, and do not paste text from any AI tool.
2. **AI assistance:** check the final venue's rules on disclosing AI assistance, and follow them.
3. Every number comes from the repo file the brief names; emulated results are labelled emulated.
4. Ma'am's plagiarism and AI-content check comes once the draft is ready (reported by Harsh).

## Section names

Ma'am's headings for the 6-page version, and how they map to the briefs:

| Ma'am's heading | Briefs |
| --- | --- |
| I Introduction | Introduction |
| II Literature Survey | Background + Related Work |
| III Methodology | Approach and policies + Setup and Emulator |
| IV Results and Discussion | Results + Discussion and Limitations |
| V Conclusion | Conclusion and Future Work |
| References | (`paper/refs.bib`) |

The briefs keep their original titles (I to VIII); the 10-page version uses them as they are. `paper/main.tex` still has the earlier skeleton order (Method, Experimental Setup, Results, Limitations, Related Work, Conclusion, `\nocite{*}`); this card did not change it.

## Page budgets

**10-page version (CCGrid).** Body 8.75 pages plus about 1 page of references, so 9.75 of 10 pages; the title block and any floats count inside these budgets.

| Section | Pages |
| --- | --- |
| Abstract | 0.2 |
| I Introduction | 0.9 |
| II Background | 0.5 |
| III Related Work | 1.0 |
| IV Approach and policies | 1.4 |
| V Setup and Emulator | 1.25 |
| VI Results | 2.5 |
| VII Discussion and Limitations | 0.75 |
| VIII Conclusion and Future Work | 0.25 |
| References | about 1 |

**6-page version: provisional, assumptions not confirmed** (references count; paper size and anonymity unknown). Sum 5.95.

| Section | Pages |
| --- | --- |
| Abstract | 0.15 |
| I Introduction | 0.6 |
| II Literature Survey (Background + Related Work) | 1.0 |
| III Methodology (Approach + Setup) | 1.6 |
| IV Results and Discussion | 1.6 |
| V Conclusion | 0.2 |
| References | 0.8 |

In the shared sections (Literature Survey, Methodology, Results and Discussion) the owners split the pages between the two briefs; no split is fixed here.

## Index

| Section | Owner | Pages: 10-page / 6-page (provisional) | Brief | Status |
| --- | --- | --- | --- | --- |
| Abstract | Harsh | 0.2 / 0.15 | `BRIEF_abstract.md` | brief written 2026-11-19; text not started |
| I Introduction | Ishita (Harsh rewrites the contribution paragraph after the Results are final) | 0.9 / 0.6 | `BRIEF_introduction.md` (PDF: `pdf/BRIEF_introduction.pdf`) | brief written; text not started |
| II Background | Ma'am (draft exists); Ishita checks citations and adds missing references to `paper/refs.bib` | 0.5 / shared 1.0 (Literature Survey) | `BRIEF_background.md` (PDF: `pdf/BRIEF_background.pdf`) | brief written; state of her draft noted 2026-11-19 |
| III Related Work | Ma'am (draft exists); Ishita checks citations and adds missing references to `paper/refs.bib` | 1.0 / shared 1.0 (Literature Survey) | `BRIEF_related_work.md` (PDF: `pdf/BRIEF_related_work.pdf`) | brief written; citation check open |
| IV Approach and policies | Ma'am with Harsh (Methodology) | 1.4 / shared 1.6 (Methodology) | `BRIEF_approach.md` | brief written; diagrams 1 and 2 are rough drafts |
| V Setup and Emulator | Ma'am with Harsh (Methodology); Nikhil built the emulator and answers emulator questions | 1.25 / shared 1.6 (Methodology) | `BRIEF_setup_emulator.md` | corrected 2026-11-19; diagram 3 is a rough draft |
| VI Results | Harsh | 2.5 / shared 1.6 (Results and Discussion) | `BRIEF_results.md` | brief written; LaTeX assets not compiled |
| VII Discussion and Limitations | Harsh | 0.75 / shared 1.6 (Results and Discussion) | `BRIEF_discussion.md` | brief written |
| VIII Conclusion and Future Work | Harsh | 0.25 / 0.2 | `BRIEF_conclusion.md` | brief written |
| Diagram restyling | Nikhil, if he responds; otherwise the draft diagrams stay | n/a | n/a | rough drafts |

The PDF copies of the Introduction, Background and Related Work briefs (`docs/briefs/pdf/`) are for Ma'am and Ishita; they are regenerated from the `.md` files, so the `.md` file is the source.

## Assets

- LaTeX tables and figure for Results: `paper/generated/tab_verdicts.tex`, `tab_p95_cold.tex`, `tab_cost.tex`, `fig_cold_share.tex`. **They were not compiled** by the agent. Previews (matplotlib, not LaTeX) are in `paper/generated/preview/`.
- Diagrams (rough drafts, content checked): `paper/generated/diagrams/system_overview`, `timeline_policies` (Approach brief) and `emulator_pipeline` (Setup brief), each as PDF and PNG.
- **In the 6-page version keep:** one table that carries p95, cold share and the verdict for each workload (today `tab_p95_cold.tex` and `tab_verdicts.tex` are separate files, so combining them is a layout task and must not change any number), the cold-share figure `fig_cold_share.tex`, and the timeline diagram `paper/generated/diagrams/timeline_policies` (it explains `plan_width` better than a paragraph). The system-overview diagram `paper/generated/diagrams/system_overview` is optional: only if it fits at single-column size. Write the cost and the emulator constants as short text instead of `tab_cost.tex` and diagram 3.
- Make them again: `python scripts/make_preview_figures.py --run runs/e1v2 --out paper/generated/preview`, `python scripts/make_diagrams.py --out paper/generated/diagrams`, `python scripts/briefs_to_pdf.py docs/briefs/BRIEF_introduction.md docs/briefs/BRIEF_background.md docs/briefs/BRIEF_related_work.md --out docs/briefs/pdf`.

## Framing shared by all briefs

- Lead with cold starts and the cold-call share, with the pre-registered p95 verdict beside it.
- `plan_width` is the main policy; `plan_score` is a negative result; the SpecBox-style variants are descriptive stand-ins, not reproductions; no novelty claim over SpecBox.
- Every number comes from a repo file named in the brief; emulated results are labelled emulated; nothing is called validated.

## Not verified

The number checker confirms that a number appears in a named file, not that it is the right number for the sentence; briefs must still be read against their sources. The LaTeX assets were not compiled. Statements about prior work beyond `docs/prior_work_notes.md` and `paper/refs.bib` are marked "not verified, Ishita to check". The 6-page version's rules (references, anonymity, paper size) are not confirmed.

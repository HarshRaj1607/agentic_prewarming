# Nikhil: emulator and baseline policies

Role: implementation. You build the part that every result depends on, so be careful and test first.

## Your cards

1. **SC-05 Emulator** (step S4 in `SPEC.md`). Branch: `nikhil/emulator`.
   - Build the deterministic discrete-event simulator described in `SPEC.md` sections 2.2 and 2.3.
   - Write tests T1 to T8 first (section 4), show them failing, then implement until they pass.
   - Use synthetic traces until Harsh's real traces exist. The trace format is in `SPEC.md` section 2.1; Harsh will add `schemas/trace.schema.json` after SC-04.
   - Done when: T1 to T8 pass, 1,000 synthetic tasks replay in under 10 seconds, and the same seed gives byte-identical results.
   - You need no LLM key.
2. **Baseline policies** (part of step S5), after the emulator is merged. Branch: `nikhil/policies`.
   - `all_separate`, `all_merged`, `fusion_rule`, `keep_warm`, `plan_all`, `history_only`, `oracle` as defined in `SPEC.md` section 2.4. Harsh writes `plan_score` himself.
   - Policy tests: no policy may read a future event (except `oracle`), and fitted parts use only training task ids.

## Ask Harsh before you

- change anything that affects results (billing rule, how a prewarm is counted, cold-start handling);
- add a feature that is not in the spec.

## Hand-off

Open a PR for each card. In `docs/team/nikhil_log.md`, say what you tested, what you did not, and any assumption you made. Harsh will walk one trace through your emulator by hand to check it.

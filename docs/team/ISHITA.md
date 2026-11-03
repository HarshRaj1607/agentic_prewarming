# Ishita: tasks, reading notes and status

Role: coordination and delivery, plus coding where it helps. You keep the project moving and make sure the written side keeps up.

## Your cards

1. **More tasks** (extension of SC-03). Branch: `ishita/tasks`.
   - Harsh will tell you what to add. Goal: about 8 tasks per app in `config/apps.yaml`, including some long ones (4 to 6 tool calls), some ambiguous ones, and some where a search can come back empty.
   - Done when: `make mcp-smoke` and `make lint && make test` pass, and Harsh has read the new queries.
2. **Reading notes** (step S1 reading, no claims yet). Branch: `ishita/reading`.
   - Read in full: SpecBox (arXiv 2607.23933), PASTE (Microsoft Research, 2026), Xanadu (Middleware 2020), Lin et al. (TPDS 2023), ORION (OSDI 2022), WiseFuse (SIGMETRICS 2022), Provuse (arXiv 2603.06170).
   - For each paper fill one row in `docs/related_work.csv` with columns: id, citation, year, venue, url, read_level, problem, method, call_graph_assumption, uses_llm_plan, does_prewarming, relevance_1to5, notes. Use `read_level = full` only if you read the full text.
   - Start with SpecBox and write one paragraph: how does it use the plan, does it report any serverless or Lambda result, is code available?
   - These are reading notes. Do not write novelty claims.
3. **Weekly update.** Every Friday, write 3 to 5 lines for the supervising professor from `SPRINT.md` and the team logs, and send them to Harsh to approve.

## Ask Harsh before you

- change the apps or tasks in a way that affects the tool list;
- state anything as novel in writing.

## Hand-off

Open a PR for each coding or docs card. In `docs/team/ishita_log.md`, record what you did, what is left, and what you need from someone.

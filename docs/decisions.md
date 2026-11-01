# Decisions log

Format: date, choice, reason, alternative considered. Post-hoc changes (after seeing results) are marked POST-HOC.

## 2026-11-01, SC-02 (S0)

1. **License: MIT.** Reason: SPEC default, simple. Alternative: Apache-2.0 (patent grant, longer).
2. **GNU Make installed with winget (GnuWin32.Make 3.81)** so the spec's `make` targets work on Windows. It lands in `C:\Program Files (x86)\GnuWin32\bin`, which is not on PATH by default; add it to PATH or run `export PATH="$PATH:/c/Program Files (x86)/GnuWin32/bin"` in Git Bash. Alternative: a PowerShell task runner (deviates from SPEC).
3. **Makefile later targets are stubs** (`mcp-smoke e0 e1 e2 reproduce` print "not implemented yet") until their cards.
4. **Pricing region: us-east-1.** The AWS pricing page only showed US East prices; no ap-south-1 table was found. FAME ran in ap-south-1, so absolute dollars may differ. Rankings are the claim, not dollars.
5. **LLM price rows use gpt-4o-mini** (0.15 / 0.60 USD per 1M tokens, standard tier, accessed 2026-11-01) as a reference row only, because FAME used that model. Replace when B1 picks the real model (SC-04).
6. **Cold-start, keep-alive and the other timing constants are assumptions** with ranges. No source was found in this session. They are marked `swept: true`.
7. **Constants test also requires `range` for every assumption row** (so "swept" has a grid to refer to).

## Resolved 2026-11-02: sweep scope (SPEC tension)

Harsh decided option (a): in E1 the four non-grid assumption rows (`merged_cold_start_multiplier`, `warm_overhead_ms`, `remote_call_overhead_ms`, `ping_handler_ms`) are fixed at a mid value; they are swept in a separate sensitivity table. E1's main grid stays cold start x keep-alive. To be written into `PREREG.md` at SC-07. The original question follows.

### Original question

SPEC S0 says every `assumption` row is swept in E1, but SPEC section 3 defines the E1 grid as only cold start (4 values) x keep-alive (3 values). Five more assumption rows have ranges: `merged_cold_start_multiplier`, `warm_overhead_ms`, `remote_call_overhead_ms`, `ping_handler_ms` (and the grid ones). I have not decided how E1 sweeps them. Options: (a) fix them at a mid value in E1 and sweep them in a separate sensitivity table; (b) add them to the E1 grid (grid explodes). Decide before SC-07 / `PREREG.md`.

## FAME repository license

**Could not verify.** `https://github.com/dream-lab/FAME` returned HTTP 404 on 2026-11-01. A web search found no FAME repository, and the dream-lab organisation page showed only 10 of 37 repositories (none named FAME). The repo may be private, renamed or not yet released. Blocker B3 stays open: tools and traces from FAME cannot be assumed. SC-03 must use other open-source MCP servers.

## Unverified items

- `lambda_billing_granularity_ms = 1` was not confirmed on the fetched pricing page (marked TODO in the constants note).
- Mumbai (ap-south-1) prices were not found.

## 2026-11-02, SC-03 (S1)

1. **Servers are our own small FastMCP servers** (calc, logs, papers, rag, chart; 12 tools), MIT like the repo, no keys needed. Reason: FAME's repo is unavailable (404, see B3), and local servers are offline and deterministic. Alternative: third-party servers. I tried the PyPI `mcp-server-time` (MIT) but it needs `mcp>=2.3` while the FastMCP API used here is v1, so I dropped it. The only third-party code used is the MCP Python SDK (`mcp`, MIT), pinned `>=1.2,<2` (installed 1.30.0).
2. **Papers and logs are synthetic.** `papers.json` is 8 abstracts written for this project (not real papers, no real authors); `sample.log` is a deterministic 120-line log (no randomness). Reason: reproducibility, and no invented citations. The "arXiv search" slot is a local search over these.
3. **Tool servers read bundled data from the package**, the chart server writes SVG to `runs/charts/` (git-ignored). Chart output is SVG text, not PNG, to avoid a plotting dependency.
4. **Apps:** research (4 tools), logs (5 tools), report (4 tools); 5 tasks each, written by the agent, for Harsh to review. Tools are shared across apps (calc, chart).
5. **Smoke test** (`make mcp-smoke`) starts each server over stdio, calls every listed tool once with a fixed sample, and fails if any call errors, a tool has no sample, or fewer than 12 tools exist. Latencies it prints are local, not Lambda.

### Server licenses and keys

| Server | Tools | Source | License | Key needed |
| --- | --- | --- | --- | --- |
| calc | 3 | this repo | MIT | no |
| logs | 3 | this repo | MIT | no |
| papers | 2 | this repo | MIT | no |
| rag | 2 | this repo | MIT | no |
| chart | 2 | this repo | MIT | no |
| MCP Python SDK (library) | n/a | PyPI `mcp` 1.30.0 | MIT (per package metadata) | no |

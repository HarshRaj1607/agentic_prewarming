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

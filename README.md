# Plan-based prewarming for MCP tools on FaaS

Student research project. Start with `PROJECT_BRIEF.md`, then `SPEC.md`, then `SPRINT.md`.
Everything is emulated; no AWS account is needed.

## Setup

Requirements:

- Python 3.11 or newer
- Git
- GNU Make (available as `make` in PowerShell, Git Bash, or a Unix shell)

From the repository root, create the virtual environment and install the project:

```text
make setup
```

Run the checks:

```text
make lint
make test
make mcp-smoke
```

The smoke check calls all local MCP tools and writes its chart output under
`runs/charts/`. No API key is needed for these checks.

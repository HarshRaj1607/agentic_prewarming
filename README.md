# Plan-based prewarming for MCP tools on FaaS

Student research project. Start with `PROJECT_BRIEF.md`, then `SPEC.md`, then `SPRINT.md`.
Everything is emulated; no AWS account is needed.

## Setup

Requirements:

- Python 3.11 or newer
- GNU Make

On Windows, install GNU Make if it is not already available (for example,
`winget install ezwinports.make`), then open a new terminal so the updated
`PATH` is loaded.

From the repository root, create the virtual environment and install the
project dependencies:

```text
make setup
```

Run the checks:

```text
make lint
make test
make mcp-smoke
```

The smoke check calls all local MCP tools once. No API key is needed for these
commands.

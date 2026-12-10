# Installed Codex flags

Checked locally on 2026-12-09 with `codex exec --help`, `codex --help`, and `codex --version`. The installed executable reports `codex-cli 0.174.0-alpha.17`.

| Purpose | Installed spelling | Placement |
| --- | --- | --- |
| Noninteractive call | `exec` | Subcommand |
| Allow isolated non-repository work directory | `--skip-git-repo-check` | After `exec` |
| Sandbox policy | `-s`, `--sandbox` | After `exec` |
| Optional free-text model | `-m`, `--model` | After `exec`; omitted for an empty name |
| Structured output | `--output-schema FILE` | After `exec` |
| Final reply file | `-o`, `--output-last-message FILE` | After `exec` |
| Images | `-i`, `--image FILE` | After `exec`; repeat for each image |
| Live search | `--search` | Root option, before `exec` |
| Prompt on standard input | `-` | Final argument |
| Saved authentication preflight | `login status` | Separate invocation, 20-second timeout |

The installed `exec --help` does not list `--search`; root help does. Therefore the provider uses this shape when live search is requested and supported:

```text
codex [--search] exec --skip-git-repo-check --sandbox <llm.sandbox> [-m <model>] [--output-schema <schema-file>] -o <last-message-file> [-i <image> ...] <llm.extra_args...> -
```

The provider checks root help once per process when search is first requested and omits the flag if unavailable. Help and authentication checks are not model executions and do not consume the LLM quota. Every command uses an argument list; prompt text is always supplied through standard input.

A live smoke call using the saved login, empty model name, read-only sandbox and smoke schema passed on this Mac. The Windows `.cmd` executable path is exercised by the same stub tests in the configured Windows CI job; Windows execution was not available locally.

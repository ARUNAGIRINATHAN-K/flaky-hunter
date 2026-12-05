# Contributing to `flaky-hunter`

Contributions are welcome for skill instructions, archetype checklists, fix patterns, helper scripts, and documented before/after examples.

## How to Contribute

1. **Before/After Examples:** Add a new file under `examples/before-after/` (for example, `04-network-mock.md`). Clearly label whether the example is **illustrative** or from a **verified real PR** (with a link and reproduction/verification output). Reference the matching pattern number in `references/fix-patterns.md`.
2. **Helper Scripts (`scripts/`):** Keep scripts dependency-free (Bash or Python 3 standard library only). Add or update unit tests in `tests/`.
3. **Skill & Reference Docs (`SKILL.md`, `references/`):** Keep `SKILL.md` cross-platform—do not assume tool names specific to a single agent CLI. Never recommend `sleep()`, `.retry()`, or `.skip` as primary fixes.

## Running Local Checks

```bash
python3 -m unittest discover -s tests -v
./scripts/repro-loop.sh "echo ok" 3
./install.sh --help
```

## Pull Requests

- Keep diffs focused on one change.
- Do not include secrets, tokens, or unverified claims/benchmarks.


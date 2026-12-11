# dev-team:mutation-kill, procedure part 3


## Go is advisory

go-mutesting is alpha-quality and has no per-test coverage analysis. For Go,
`mutation-kill` runs in **advisory** mode: it logs survivors and the generated
tests but **does not commit** — the operator applies them manually. Pair with
`go test -fuzz` for boundary discovery (see `skills/mutation-testing/references/languages/go-go-mutesting.md`).

## Relationship to other skills

- `dev-team:mutation-testing` — advisory: runs the tool and classifies survivors for a human. `mutation-kill` is the autonomous loop that drives the count down. Complementary.
- `/test-upgrade` — may invoke `mutation-kill` during Phase 3 (per-Story) and Phase 4 (`--all` convergence) when the operator opts into autonomous improvement.

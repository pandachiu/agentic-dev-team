# Workflow: dev-team:design-it-twice

Source: [plugins/dev-team/skills/design-it-twice/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/design-it-twice/SKILL.md). Source SHA-256: `b84df5de5b6db273ad57e2d61d49f0cfa82823436c12a6fc49ead993a9799632`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:design-it-twice [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/design-it-twice/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Design It Twice

## Overview

Your first design idea is rarely your best. This skill generates multiple radically different interface designs for a module by dispatching parallel sub-agents with divergent constraints, then compares them so the user can make an informed choice. Based on "Design It Twice" from John Ousterhout's *A Philosophy of Software Design*.

This skill is about **interface shape**, not implementation. Don't write code — design the contract.

## When to Use

- Designing a new module, service, or API boundary
- Refactoring an existing interface that feels wrong
- Any time there's a non-obvious choice about how to expose functionality
- When the Architect agent identifies a new module boundary during planning

## Process

### 1. Gather Requirements

Before designing, understand the constraints:

- What problem does this module solve?
- Who are the callers? (other modules, external users, tests)
- What are the key operations?
- What should be hidden inside vs exposed?
- Any hard constraints? (performance, compatibility, existing patterns in the codebase)

Explore the codebase to find existing patterns and conventions. Ask the user only for what you can't determine from the code.

### 2. Generate Designs (Parallel Sub-Agents)

Spawn 3+ sub-agents simultaneously using the native agent dispatcher. Each must produce a **radically different** approach — not variations on a theme.

Assign each agent a different design constraint:

| Agent | Constraint | Optimizes for |
|-------|-----------|---------------|
| 1 | "Minimize the interface — aim for 1-3 methods max" | Simplicity, deep module |
| 2 | "Maximize flexibility — support many use cases and extension" | Generality, future-proofing |
| 3 | "Optimize for the most common caller — make the default case trivial" | Ergonomics, productivity |
| 4 | (optional) "Design around ports & adapters for cross-boundary deps" | Testability, isolation |

Each sub-agent produces:
1. **Interface signature** — types, methods, parameters
2. **Usage example** — how a real caller would use it
3. **What it hides** — complexity kept internal
4. **Trade-offs** — what you gain and what you give up

### 3. Present Designs

Show each design sequentially so the user can absorb one before seeing the next. Don't use comparison tables for the designs themselves — prose is better for understanding trade-offs.

### 4. Compare

After presenting all designs, compare them on these dimensions:

- **Interface simplicity**: fewer methods and simpler params = easier to use correctly
- **Depth**: small interface hiding significant complexity (good) vs large interface with thin implementation (bad)
- **Ease of correct use** vs **ease of misuse**
- **Implementation efficiency**: does the interface shape allow efficient internals?
- **Testability**: can callers test against this interface without mocking internals?

Give your own recommendation — which design is strongest and why. If elements from different designs would combine well, propose a hybrid. Be opinionated.

### 5. Synthesize

Ask the user:
- "Which design best fits your primary use case?"
- "Any elements from other designs worth incorporating?"

The final design often combines insights from multiple options.

## Anti-Patterns

- Don't let sub-agents produce similar designs — enforce radical difference via constraints
- Don't skip the comparison step — the value is in the contrast
- Don't implement — this is purely about interface shape
- Don't evaluate based on implementation effort — that's a separate concern

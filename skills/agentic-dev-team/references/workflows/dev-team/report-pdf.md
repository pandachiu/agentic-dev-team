# Workflow: dev-team:report-pdf

Source: [plugins/dev-team/skills/report-pdf/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/report-pdf/SKILL.md). Source SHA-256: `2bcadc89ae456978db8ce72f4b9bada807d32c36442443d93d28a252a60b27aa`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:report-pdf [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<path.md> [--out <path>]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/report-pdf/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Report PDF

Role: worker. This command renders one Markdown report to a styled PDF via the
shared render module. It is a mechanical wrapper — no reasoning, no file-by-file
searching. It never modifies the source Markdown.

You have been invoked with the `dev-team:report-pdf` command.

## Arguments

- `<path.md>` (required) — path to the Markdown report to render (for example
  `.dev-team-reports/code-review.md` or `.dev-team-reports/test-health-2026-07-16.md`).
- `--out <path>` (optional) — output PDF path. Defaults to the source path with
  a `.pdf` extension, next to the source. A missing parent directory is created.

If no path argument is supplied, report `path required — usage: dev-team:report-pdf <path.md> [--out <path>]` and stop.

## Steps

Invoke the shared render module through `hooks/py.sh` (never `python3`
directly — the shim resolves a real Python 3 on Windows too), passing the
arguments through verbatim:

```bash
sh "$ADT_COMPONENT_ROOT/hooks/py.sh" "$ADT_COMPONENT_ROOT/hooks/lib/report_pdf.py" <path.md> [--out <path>]
```

The module detects a PDF engine (fallback order: pandoc + headless
Chrome/Chromium → pandoc + weasyprint → pandoc + wkhtmltopdf → md-to-pdf) via
runtime probes, converts the report with the bundled `report-print.css`, and
prints a `Rendering PDF via <engine>…` progress line followed by one result
line. Report its output as-is:

- **Exit 0, `PDF written: …`** — the styled PDF was produced; report the output
  path and engine verbatim.
- **Exit 0, skip message (`No PDF engine found. Install one, …`)** — no engine
  was available. Report the skip message verbatim, including the single install
  hint. This is non-fatal: the source Markdown is untouched.
- **Exit 1, `PDF not rendered: …`** — the source file was missing, or an engine
  was present but conversion failed. Surface the stderr message verbatim.
- **Exit 2** — usage error (argparse); surface the message verbatim.

Do not add commentary beyond the module's own lines.

## Related

- `hooks/lib/report_pdf.py` — the shared render module this command wraps; the
  same module backs the `--pdf` flag on report-producing skills (see
  [`../../knowledge/report-pdf-integration.md`](../../../assets/plugins/dev-team/knowledge/report-pdf-integration.md)).
- [`../../knowledge/report-to-pdf.md`](../../../assets/plugins/dev-team/knowledge/report-to-pdf.md) — the
  underlying pandoc + headless-Chrome recipe and why this toolchain.
- [`../../knowledge/report-output-location.md`](../../../assets/plugins/dev-team/knowledge/report-output-location.md)
  — where each report-producing skill writes its Markdown.

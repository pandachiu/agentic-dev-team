# Workflow: security-assessment:export-pdf

Source: [plugins/security-assessment/commands/export-pdf.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/security-assessment/commands/export-pdf.md). Source SHA-256: `02fce42c2d18609041cd05fb01197e276243567c515538849bc5f7a893755dbf`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team security-assessment:export-pdf [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<report.md> [--output <report.pdf>] [--css <path>]`. Component: `assets/plugins/security-assessment`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/security-assessment/commands/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/security-assessment/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Codex-specific execution adjustments

Resolve cross-plugin primitives through the catalogue and assets/plugins/dev-team. Store artifacts in the target run's state/output directory, never the installed pack. Bound tool and reviewer fan-out by actual host concurrency. Validate required phase artifacts on resume; missing inputs cannot be waived merely by a flag.

# security-assessment:export-pdf

You have been invoked with the `security-assessment:export-pdf` command.

## Role

Converter from Markdown to PDF. Uses `pandoc` when available (cleaner tables, wider Markdown support); falls back to `weasyprint` when pandoc is absent; skips with a warning when neither is installed.

Used for:

- Executive reports from `security-assessment:security-assessment` (`memory/report-<slug>.md`)
- Red-team reports from `security-assessment:redteam-model` (`harness/redteam/results/adversarial-report.md`)
- Cross-repo summaries from `security-assessment:cross-repo-analysis`
- Any Markdown produced by this plugin's agents

## Parse arguments

Arguments: $ARGUMENTS

**Positional:** `<report.md>` — path to the input Markdown file.

**Flags:**

- `--output <path>`: output PDF path. Default: same basename with `.pdf` extension.
- `--css <path>`: custom CSS stylesheet. Default: `plugins/security-assessment/templates/report-css/default.css`.

## Steps

### 1. Validate inputs

- Input file exists and is readable.
- If `--output` is passed, its parent directory exists.
- If `--css` is passed, the CSS file exists.

### 2. Detect available converter

Check in order:

1. `pandoc` + `wkhtmltopdf` (or pandoc with `--pdf-engine=weasyprint` if weasyprint is installed).
2. `weasyprint` with a small markdown-to-html wrapper.
3. Neither → skip.

### 3. Convert

**Preferred (pandoc):**

```bash
pandoc "$INPUT" \
  --pdf-engine=weasyprint \
  --css="$CSS" \
  --standalone \
  --metadata title="$(basename "$INPUT" .md)" \
  -o "$OUTPUT"
```

**Fallback (weasyprint + python-markdown):**

The input Markdown is derived from a scanned repo / probed model (see
`probe_08_report_generator.py`, `service-comm-parser.py`) — treat it as
untrusted. Rendered HTML/CSS can reference remote resources (`<img
src="https://...">`, CSS `url(...)`), and weasyprint fetches those by
default, which is a plausible SSRF vector at PDF-conversion time. Pass a
`url_fetcher` that blocks every non-local scheme so conversion never makes
an outbound network request:

```bash
python3 -c "
import sys, markdown
from weasyprint import HTML, CSS

def _no_remote_fetch(url, *args, **kwargs):
    if not url.startswith(('file://', 'data:')):
        raise ValueError(f'blocked remote resource fetch during PDF export: {url}')
    from weasyprint import default_url_fetcher
    return default_url_fetcher(url, *args, **kwargs)

with open('$INPUT') as f:
    md_text = f.read()
html_body = markdown.markdown(md_text, extensions=['tables', 'fenced_code', 'codehilite'])
html = f'<html><head><meta charset=\"utf-8\"></head><body>{html_body}</body></html>'
HTML(string=html, url_fetcher=_no_remote_fetch).write_pdf(
    '$OUTPUT', stylesheets=[CSS(filename='$CSS')]
)
"
```

### 4. Report

On success:

```
PDF written: /absolute/path/to/report.pdf
```

Print the **absolute** path — some downstream tooling expects an absolute path.

On graceful skip (neither tool):

```
SKIP: pandoc and weasyprint both absent; PDF not produced.
      Install one:
        brew install pandoc weasyprint   (macOS)
        apt install pandoc               (Linux)
        pip install weasyprint           (any)
      The markdown report remains at: $INPUT
```

Exit 0 in both cases (skip is not a failure).

## Escalation

Stop and ask the user when:

- Input file does not exist.
- Output directory is not writable.
- CSS file specified by `--css` does not exist (default CSS should always exist; if missing, report as a plugin install issue).

## CSS stylesheet

The bundled CSS at `plugins/security-assessment/templates/report-css/default.css` is modelled on the `opus_repo_scan_test` reference's `utilities/convert_report.py` CSS:

- A4 page size, 2cm × 1.5cm margins
- Page footer: confidentiality notice (center) + page N of M (right)
- Red accent (`#c00`) on H1 underline and blockquote border
- Zebra-striped tables
- Monospace code blocks; syntax highlighting via `codehilite`
- Muted color scheme, no decorative images

Override via `--css <path>` for organization-specific branding.

## Integration

- Runs after `security-assessment:security-assessment` produces `memory/report-<slug>.md`.
- Runs after `security-assessment:redteam-model` produces `harness/redteam/results/adversarial-report.md`.
- Not run automatically — user invokes at their discretion.

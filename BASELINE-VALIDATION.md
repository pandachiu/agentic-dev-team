# Agentic Dev Team v0.8.3 development baseline

Validated on 11 December 2026. This imports the existing release intact; it does not implement v0.9.0 or prepare a new distributable release.

## Repository and versioning

- Repository: <https://github.com/pandachiu/agentic-dev-team>.
- Default branch: `main`. The existing initial README commit `8b82cc8cb849f84e24a38790c9c7a5e2439c3e9f` is retained as the parent of the import.
- Baseline tag: `v0.8.3`, identifying the imported baseline commit. No pre-existing tag of that name was observed.
- Git is the development source of truth. Commits and branches identify development iterations; semantic versions change when preparing tested distributable releases. The plugin store is for distribution. No release automation is introduced.
- Repository visibility and Git configuration are unchanged.

## Import integrity

Source: the supplied `current.tar.gz`, SHA-256:

```text
e52543ca86137138a61e84d3fe1ff276d7bb9ed6c3950cbc13bb8770de599c58
```

All **1,175 package files** are imported with identical bytes and original executable flags. Hidden files, package layout, upstream licences/notices, provenance, historical release documentation, packaged assets and tests are preserved. The archive contains regular files/directories only. All archived regular files have mode `0644`, including script entrypoints; representative files in the local installation agree. No executable flags were invented or repaired. Scripts used for validation were invoked through their interpreter.

All **1,173 entries in the existing `SHA256SUMS` match**, with no missing or mismatched listed file. The manifest omits itself and `.codex-plugin/plugin.json`; both omissions were investigated, and both files match the archive exactly. The original checksum manifest is unchanged. The archive digest and a complete private import file map additionally bind those files.

The only repository additions beyond the package are `.gitignore`, `.gitattributes` and this record: **1,178 tracked files in total**. The archive README replaces the initial repository-title README; the original remains in Git history. Neither plugin manifest nor the gateway version was incremented: both manifests and the gateway report `0.8.3`. Historical metadata versions are retained as supplied.

## Repository hygiene and staged-content review

`.gitignore` excludes local engineering state, worktrees, plans/reports, Python/tool caches, IDE files, credential/environment/key files, generated logs and evaluation/application run output. Runtime-directory rules are root-scoped; intentional packaged assets and fixtures remain visible. All 1,175 archive files were checked against the ignore rules and none is excluded. Eleven representative ignore/fixture cases passed.

`.gitattributes` disables text conversion to preserve release bytes and fixture line endings. Staged package blobs and modes were compared with the archive. No local runtime evidence, application data, credentials or machine-specific configuration is included in the intended commit. Raw validation/scanner logs and scratch repositories remain in ignored `.baseline-evidence/`.

An independent content review covered the package and staged files for credentials, private endpoints, company/application data, personal/machine paths and runtime artifacts. Offline Gitleaks 8.30.0, using its built-in rules without a finding baseline or suppression, reported **two findings (exit 1)**. Both were reviewed as benign: documentation prose and an intentional synthetic hardcoded-key detector fixture. They were preserved; the scan is not described as zero-findings. No confidentiality blocker was identified. Existing company/task names in historical release documentation were reviewed; no company source, provider payloads, account data or private service endpoints were found.

## Native regression tests

Fresh execution against the imported source: **217 tests across all 12 native unittest modules passed**, with zero failures, errors or skips. Python version: `3.14.2`. Tests use fake Codex/GitHub executables and disposable local Git repositories, not live model or publication calls. Temporary fixture parents and full output were retained locally under the ignored evidence directory; normal test cleanup removes completed fixture repositories.

| Suite group | Tests | Unittest elapsed | Result |
|---|---:|---:|---|
| Flow, policy, review context, revision budget, amendment resubmission | 73 | 187.066 s | PASS |
| Runner, runtime/hooks, agents, lifecycle, legacy delivery, PR preflight/publication | 144 | 175.955 s | PASS |

The groups ran concurrently; these durations are not an end-to-end elapsed-time measurement. Commands were run from `skills/agentic-dev-team/scripts` with bytecode disabled and isolated fixture directories:

```sh
python3 -B -m unittest -v test_adt_flow test_adt_policy test_review_context test_adt_budget test_amendment_resubmission
python3 -B -m unittest -v test_agent_runner test_adt_runtime test_adt_agents test_adt_lifecycle test_adt_delivery test_adt_pr test_adt_pr_publish
```

Retained log SHA-256 digests:

```text
coordinator-tests.log 2243354952870c7b731911473bc0799a716a16e40d97cb64a70cd65f500caea6
runtime-tests.log     735be458f5a0b6c5397ba33dc9fd54a3a31639009fea0ea82468691aad11ef62
```

## Package validation

| Check | Result |
|---|---|
| Native structural audit of root and hidden plugin manifests and skill tree | PASS; no reported issues |
| Gateway version | `0.8.3` |
| Python AST parsing | All 417 files passed |
| JSON parsing | All 33 files passed |
| YAML syntax parsing with Ruby Psych | All 16 files passed |
| Catalogue resource references | All 120 workflows and 63 roles resolve to packaged files |
| Staged whitespace check | PASS |
| Original package content/modes | Unchanged |

Native audit/version commands, run from the repository root:

```sh
python3 -B skills/agentic-dev-team/scripts/adt.py audit plugin.json
python3 -B skills/agentic-dev-team/scripts/adt.py audit .codex-plugin/plugin.json
python3 -B skills/agentic-dev-team/scripts/adt.py audit skills/agentic-dev-team
python3 -B skills/agentic-dev-team/scripts/adt.py version
```

## Limits and outstanding baseline matters

No import/checksum discrepancy or failing native regression remains. The two benign secret-scanner findings and original non-executable script modes are recorded above; neither was changed to make validation pass.

Structural/syntax checks are not complete standards-schema, security or live-runtime certification. Native tests use synthetic agent/approval identities; they do not establish actual independent model execution or host hook activation. The retained upstream evaluation corpus and its full upstream test suites are not bundled. Existing limitations and outstanding work in the historical `PACKAGING-VALIDATION.json` and release documentation remain unchanged; no unrelated correction was attempted.

The installed plugin was not modified, no plugin-store release was published, no autonomous execution development was begun, and the historical Talkdesk upgrade was not resumed. Branch/tag push and independent verification of the final remote objects are recorded separately after this commit; this pre-commit record does not claim those future results.

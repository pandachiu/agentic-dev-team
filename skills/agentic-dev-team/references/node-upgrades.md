# Node.js and JavaScript ecosystem upgrade review

Apply this guidance only where relevant to the diff. Establish source/target runtime and package-manager versions, and consult documentation matching them. Detect npm, pnpm, Yarn or another manager from the repository; never switch managers to run a review.

## Inspect

- Reconcile `engines`, `devEngines`, `packageManager`, runtime version files, CI and all relevant container stages/services. Verify the observed runtime separately. npm `engines` is normally advisory; a declaration is not an enforced pin. Inspect peer/optional dependencies, overrides and OS/CPU/libc constraints where changed. [package.json](https://docs.npmjs.com/cli/v11/configuring-npm/package-json/).
- Check manifest/lock agreement and the package manager/options used to create and consume the lockfile. For npm, `ci` fails on disagreement and can depend on tree-shaping flags such as `legacy-peer-deps` or `install-links`. It removes `node_modules` and installs dependencies: do not invoke it by default in a review. [npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci/).
- Trace `type`, `.js`/`.mjs`/`.cjs`, `import`/`require`, entrypoints, exports/subpath imports and tooling configuration. Check actual consumers when a package changes exports or module format. Select target-version documentation for nuanced interop rules. [Node packages](https://nodejs.org/api/packages.html).
- Check native addons, prebuilt binaries and their runtime/OS/architecture assumptions. Node-API stability does not cover all V8/libuv/Node C++ APIs or external libraries. Do not assume every Node major upgrade breaks every native package. [Node-API](https://nodejs.org/api/n-api.html#implications-of-abi-stability).
- Follow changed build tools/framework APIs into the application. Check install lifecycle scripts, generated artefacts, production dependency omission and cached native output when relevant. Separate stale CI/container configuration from observed deployment state.
- Exercise the affected CLI, service boot or built application path where safe. Unit tests that never load a changed module boundary do not establish entrypoint compatibility.

## Bounded checks

Record `node --version` and the installed package manager's version. Inspect scripts, including pre/post lifecycle scripts, before running existing tests, type/lint/build checks. Use locally installed tooling. Avoid implicit downloads through `npx` or equivalent commands.

Do not run install/ci/update, regenerate locks, invoke autofix or switch package managers during the default review. Report unavailable dependencies or target runtimes and the validation needed. A missing environment is a coverage gap; a demonstrated incompatible entrypoint is a finding. The npm v11 links above identify the documentation consulted, not a required target version.

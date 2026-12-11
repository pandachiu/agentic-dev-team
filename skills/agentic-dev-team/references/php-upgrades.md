# PHP and Composer upgrade review

Apply this guidance only to the changed surface. Establish the original/intended versions; consult the official migration entries for each intervening release. Do not assume the review environment is the deployment environment.

## Inspect

- Reconcile `require.php`, `config.platform`, lockfile constraints, CI versions, every relevant build/final container, FPM/web runtime, worker and scheduled job. Composer's simulated platform is not runtime verification. [Platform configuration](https://getcomposer.org/doc/06-config.md#platform).
- Check applicable removed/deprecated APIs, signature/type/coercion changes, defaults and extension changes at actual call sites. Follow framework/package changes into their consumers using their official migration guidance. [PHP migration index](https://www.php.net/manual/en/appendices.php).
- Compare relevant PHP extensions and INI settings across CLI, web/FPM and workers. A CLI check does not establish that other execution contexts match. [PHP configuration](https://www.php.net/manual/en/configuration.file.php).
- Inspect direct and transitive dependency changes, manifest/lock consistency, platform constraints, Composer/plugin compatibility, scripts and autoload configuration. Trace newly incompatible packages to supported application paths. Treat bypassed platform requirements as missing assurance unless a concrete incompatible dependency is established.
- Examine framework boot, requests, commands, queues, sessions/serialisation, database access and authentication only where the upgrade can affect them. Establish defects with code and version evidence, not a generic migration checklist.
- For multi-step release/migration scripts, confirm failure propagation from **every** invocation (including the first command, even if a later one succeeds). Reproduce failure of each migration step in isolation and verify non-zero overall status and unchanged/defined partial-state handling. A green application suite alone does not prove release scripts are safe.
- Respect `composer.json` `config.vendor-dir` when invoking local tools; do not assume `vendor/bin`. Check any exposure of credentials in Composer output using a sanitised reproduction, with a verified affected version and vendor guidance before making a version-specific claim. Avoid echoing real tokens into test logs.

## Bounded checks

Use installed tools and the repository's existing test/static-analysis commands. These examples inspect the current environment; record its identity and check installed Composer support before using flags:

```bash
php --version
php --ini
php -m
composer --no-plugins --no-scripts validate --check-lock --no-check-publish
composer --no-plugins --no-scripts check-platform-reqs --lock
```

Composer validation checks the manifest/lock relationship. `check-platform-reqs --lock` checks the real current platform against the lockfile, ignoring `config.platform`; it does not prove behaviour in another image. Use production-only exclusions only when that is the selected deployment context. Use `prohibits` against a stated target when useful and supported. [Composer CLI](https://getcomposer.org/doc/03-cli.md).

Do not run Composer install/update, dump-autoload, autofix, migrations or package scripts with unknown effects merely to establish a review baseline. Preserve missing-tool and missing-target-runtime gaps. An unchanged production image that no longer satisfies the upgraded runtime requirement is an introduced incompatibility, not automatically an unrelated old issue.

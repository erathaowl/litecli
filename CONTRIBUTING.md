# Contributing to LiteCLI

The development repository is [erathaowl/litecli](https://github.com/erathaowl/litecli).
See the [user guide](README.md) for SQLite, SQLCipher, private sessions and Docker examples.

## Set up a checkout

Use Git, uv 0.14.0 or newer and Python 3.14. To contribute from a personal fork, [create it
on GitHub](https://github.com/erathaowl/litecli/fork), then replace `YOUR_USER` below:

```sh
git clone https://github.com/YOUR_USER/litecli.git
cd litecli
git remote add upstream https://github.com/erathaowl/litecli.git
git switch -c my-change
uv sync --locked --extra dev
source .venv/bin/activate
```

If you have direct access, clone `https://github.com/erathaowl/litecli.git` instead
and skip the extra remote. With pip, activate a virtual environment and use
`python -m pip install -e '.[dev]'` in the checkout.

## Test a change

```sh
pytest -q
tox -e py,sqlean
ruff check
ruff format --check
ty check -v
```

`tox -e style` applies Ruff fixes and formatting; review the diff before committing.
Some CLI tests expect `ex` to point to Vim. Check with `readlink -f "$(which ex)"`.

The default tox environments do not install SQLCipher. To exercise the optional
drivers with the same Python and package versions as CI, use the repository's
`.python-version` and `uv.lock`:

```sh
uv sync --locked --extra dev --extra sqlcipher
pytest -q tests/test_sqlcipher.py tests/test_private.py
uv sync --locked --all-extras
pytest -q
```

When updating dependencies, run `uv lock --upgrade`, review `uv.lock` and run the
full driver matrix. Commit dependency changes together with the lockfile. The
lockfile applies to development and CI; wheel users resolve the requirements in
`pyproject.toml`.

Use temporary databases and unique test values. Verify that `--private` prevents
history, audit logs, debug logs and tee recordings even after another session has
installed logging handlers. Check that `--no-private` restores normal behavior.
Test both hidden input and `LITECLI_PASSWORD`, including piped SQL without a terminal.
Never attach real database contents, passwords or sensitive logs to a report.

## SQLCipher implementation notes

Keep driver selection local to `SQLExecute`. Without a key, use sqlean or SQLite.
With a key, load `sqlcipher3.dbapi2` lazily and call `set_key()` before any SQL.
Verify `PRAGMA cipher_version` and read `sqlite_master` before replacing the active
connection. Never interpolate passwords into SQL or fall back to plaintext on failure.

Only the CLI entry point should consume `LITECLI_PASSWORD`, once at encrypted
startup. Only the foreground CLI should prompt for a password. Reconnects reuse the
full connection URI and session key. Background completion refreshes must call
`SQLExecute.clone()` in the worker thread and close the independent connection
when finished. Keep `:memory:` refreshes on the owning thread.

Resolve private mode before initializing the session. Use `session_logger` for
session diagnostics so private queries cannot reach shared logging handlers.

## Submit a pull request

Start from `main`, add focused tests and update the **Unreleased** section of
[CHANGELOG.md](CHANGELOG.md). Push your topic branch to your fork and
[open a pull request](https://github.com/erathaowl/litecli/compare) against `erathaowl/litecli:main`.
Include reproduction steps, the test commands you ran and any limitations.

## Build locally

From the repository root, use a clean `dist/` directory with just one LiteCLI wheel.
The Docker build takes `dist/` as its context, not the checkout or your local databases.

```sh
uv build
uv tool install '.[sqlcipher]'
docker build -f Dockerfile -t litecli:local dist
docker run --rm litecli:local --version
docker run --rm litecli:local --private :memory: -e 'SELECT sqlite_version();'
```

## Publish a version (maintainers)

[GitHub Packages](https://github.com/erathaowl/litecli/pkgs/container/litecli) stores
an executable Linux container, not a pip index. Python wheels and source archives
are distributed through [GitHub Releases](https://github.com/erathaowl/litecli/releases).
Neither workflow publishes to PyPI.

- **Push to `main`:** [publish.yml](.github/workflows/publish.yml) tests with SQLCipher,
  builds the Python distributions, installs the wheel with SQLCipher in a non-root
  container, checks the image and publishes `ghcr.io/erathaowl/litecli:edge`.
- **Push a version tag:** [release.yml](.github/workflows/release.yml) calls the same
  workflow for the tagged commit, checks the distribution filenames against the tag,
  publishes the image with that exact tag, then creates a release with generated
  notes, the wheel and the source archive. Branches, unversioned tags and prerelease
  suffixes do not trigger a release.

Enable GitHub Actions and allow the repository's `GITHUB_TOKEN` to write packages
and create releases. If the GHCR package already exists, grant this repository
Actions write access to it. Check the package's visibility after first publication;
public repository visibility does not automatically make a package public.

Before tagging, check that CI passed on the intended `main` commit, move the
Unreleased notes into a dated version section and commit those changes. The version
comes from the Git tag via `setuptools-scm`; use three numeric components with no
leading zeros. Replace the example version with the next unused version:

```sh
git tag -a v1.2.3 -m 'LiteCLI 1.2.3'
git push origin v1.2.3
```

Check the [Actions runs](https://github.com/erathaowl/litecli/actions), both release
assets and the matching GHCR tag. Do not move an already published version tag.

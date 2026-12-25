# LiteCLI

[![CI](https://github.com/erathaowl/litecli/actions/workflows/ci.yml/badge.svg)](https://github.com/erathaowl/litecli/actions/workflows/ci.yml)
[Releases](https://github.com/erathaowl/litecli/releases) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Issues](https://github.com/erathaowl/litecli/issues)

LiteCLI is a terminal client for SQLite with syntax highlighting, schema-aware
completion, [private sessions](#private-sessions) and optional [SQLCipher 4](#encrypted-databases-sqlcipher-4) encryption.

![Table and column completion](https://raw.githubusercontent.com/erathaowl/litecli/main/screenshots/litecli.png)
[Watch the completion demo](https://raw.githubusercontent.com/erathaowl/litecli/main/screenshots/litecli.gif)

## Installation

LiteCLI requires **Python 3.14 or newer**. For a Git installation, install Git and
choose **one** command below. With uv, run `uv python install 3.14` if needed.
These commands install from
[erathaowl/litecli](https://github.com/erathaowl/litecli). The unqualified package
name on PyPI and the Homebrew formula may install a different version.

```sh
# uv: isolated command-line tool, SQLite only
uv tool install 'litecli @ git+https://github.com/erathaowl/litecli.git'

# uv: SQLite and SQLCipher
uv tool install 'litecli[sqlcipher] @ git+https://github.com/erathaowl/litecli.git'

# pip: run inside a virtual environment
python -m pip install 'litecli[sqlcipher] @ git+https://github.com/erathaowl/litecli.git'
```

These URLs select the default branch. For the SQLCipher feature branch before merge,
append `@feature/sqlcipher-support` after `.git`. To pin a release, append its tag
instead, for example `@v1.2.3`. Use a tag listed on the [releases page](https://github.com/erathaowl/litecli/releases).
To replace an existing uv installation, add `--force`. Quote the requirement in Zsh.

Use `[sqlean]` for SQLite extensions, `[ai]` for `\llm`, or combine extras, for
example `[sqlcipher,sqlean]`. From a local checkout, run `uv tool install '.[sqlcipher]'`.

### Install a release without Git

Download the `.whl` from [GitHub Releases](https://github.com/erathaowl/litecli/releases).
Replace the example version with the one you downloaded:

```sh
uv tool install './litecli-1.2.3-py3-none-any.whl[sqlcipher]'
# Alternatively, inside a virtual environment:
python -m pip install './litecli-1.2.3-py3-none-any.whl[sqlcipher]'
```

### Run the GitHub Packages image

The [GHCR image](https://github.com/erathaowl/litecli/pkgs/container/litecli) includes
SQLite and SQLCipher. Use `edge` for the latest successful build of `main`, or a
published version tag such as `v1.2.3`. The image runs on Linux x86-64.

```sh
mkdir -p data
docker run --rm -it --user "$(id -u):$(id -g)" -v "$PWD/data:/data" \
    ghcr.io/erathaowl/litecli:edge -E /data/private.db
```

Only files in the mounted directory persist after `--rm`. Mount the directory,
not just the database, so SQLite can create journal and WAL files. Use `-it` for
interactive authentication. For batch CSV output, omit `-t` and pass the password
from the environment with Docker's `-e LITECLI_PASSWORD` before the image name.

## Usage

```sh
litecli --help
litecli database.db
litecli --private database.db
litecli database.db -e 'SELECT sqlite_version();'
```

In the interactive session, try `.tables`, `.schema users` or `help`. Press Tab for
SQL, table and column completion. Schema changes trigger a refresh; use `rehash`
after another program changes the database. Use `.open other.db` to switch and
`.exit` or Ctrl-D to quit.

On first launch LiteCLI creates `~/.config/litecli/config` (or `$XDG_CONFIG_HOME/litecli/config`)
on Linux and `%LOCALAPPDATA%\dbcli\litecli\config` on Windows. Use `--liteclirc PATH`
to select another [configuration file](litecli/liteclirc).

## Encrypted databases (SQLCipher 4)

Install the [SQLCipher extra](#installation) to use `-E` or `--encrypted`.
Without that option, LiteCLI still uses SQLite (or sqlean when installed).

Open an existing encrypted database or create one with the same command:

```sh
litecli --encrypted private.db
litecli -E private.db -e 'SELECT * FROM users;'
litecli -E private.db --csv -e 'SELECT * FROM users;' > users.csv
printf 'SELECT count(*) FROM users;\n' | litecli -E private.db
litecli -E 'file:private.db?mode=ro'
```

For manual use, prefer the hidden terminal prompt. Enter a nonempty password and
confirm it for new or zero-byte files, which are initialized immediately. For SSH,
allocate a terminal (for example, `ssh -t`). Read-only mode requires an
existing, initialized database. Use `.open other.db` to switch databases: LiteCLI
asks for the new password and keeps the current database open if the switch fails.
Reconnects and background completion refreshes reuse the session password in memory.

### Automation without a terminal

Set `LITECLI_PASSWORD` for a single invocation. These examples assume the password
store entry contains only the password:

```sh
LITECLI_PASSWORD="$(pass show databases/mydb)" litecli -E database.db

LITECLI_PASSWORD="$(pass show databases/mydb)" \
    litecli -E database.db --csv \
    -e "SELECT * FROM users;" > users.csv
```

With `-E`, LiteCLI uses the variable exactly as supplied, without trimming whitespace
or prompting for confirmation. An empty or incorrect value fails without prompting.
When unset, authentication requires a terminal; piped SQL is never used as a password.
The variable applies only to initial authentication, not to `.open` for a different file.

Environment variables may be visible through process inspection or inherited by other
programs. LiteCLI removes `LITECLI_PASSWORD` from its own environment at encrypted
startup to avoid passing it to editors, pagers and other children. This does not erase
it from process memory or change the parent shell. Never put passwords in SQL or URIs.

### Troubleshooting

If support is missing, reinstall with the `sqlcipher` extra. It requires `sqlcipher3>=0.7.0`
with native `set_key()` and SQLCipher 4. Linux wheels are available for common CPython
versions on x86-64 and ARM64; platforms without a matching wheel may need a compiler
and SQLCipher development libraries. Encrypted connections do not load sqlean extensions.
If authentication fails, check the password, file and cipher settings. Only default
SQLCipher 4 settings are supported, not legacy formats, custom parameters or encrypted
in-memory databases. LiteCLI does not detect, convert or migrate plaintext databases.

## Private sessions

```sh
litecli database.db                  # Normal SQLite session
litecli --private database.db        # SQLite with in-memory history only
litecli -E database.db               # SQLCipher, private by default
litecli -E --no-private database.db  # SQLCipher with normal history and logging
```

| Database | Default | `--private` | `--no-private` | Initial password |
| --- | --- | --- | --- | --- |
| SQLite / sqlean | Normal | Private | Normal | `LITECLI_PASSWORD` ignored |
| SQLCipher (`-E`) | Private | Private | Normal | `LITECLI_PASSWORD` if defined, otherwise hidden prompt |

Private mode does not read or write persistent query history, application logs or
session audit logs. History navigation, suggestions and reverse search still work
in memory for the current session. `--logfile` and session recording (`tee` or
`.output`) are unavailable. Explicit exports such as `.once`, `\pipe_once`, CSV,
shell redirection and database backups remain available.

**Database encryption does not protect history, logs or exported files.** Normal
sessions may record SQL statements and sensitive database content. Private mode
does not control shell history, terminal scrollback, tmux history or temporary files
created by external editors. It does not encrypt a plaintext database.

See the [development and release guide](CONTRIBUTING.md) for testing and publishing instructions.

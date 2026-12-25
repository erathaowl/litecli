# litecli

[![GitHub Actions](https://github.com/dbcli/litecli/actions/workflows/ci.yml/badge.svg)](https://github.com/dbcli/litecli/actions/workflows/ci.yml "GitHub Actions")

[Docs](https://litecli.com)

A command-line client for SQLite databases that has auto-completion and syntax highlighting.

![Completion](https://raw.githubusercontent.com/dbcli/litecli/refs/heads/main/screenshots/litecli.png)
![CompletionGif](https://raw.githubusercontent.com/dbcli/litecli/refs/heads/main/screenshots/litecli.gif)

## Installation

If you already know how to install python packages, then you can install it via pip:

You might need sudo on linux.

```
$ pip install -U litecli[sqlean]
```

For MacOS users, you can also use Homebrew to install it:

```
$ brew install litecli
```

## Usage

```
$ litecli --help

Usage: litecli [OPTIONS] [DATABASE]

Examples:
  - litecli sqlite_db_name
```

A config file is automatically created at `~/.config/litecli/config` at first launch. For Windows machines a config file is created at `~\AppData\Local\dbcli\litecli\config` at first launch. See the file itself for a description of all available options.

## Encrypted databases (SQLCipher 4)

SQLCipher is optional. `litecli database.db` still uses SQLite (or sqlean if installed).
For a release that includes this feature, install with either:

```sh
uv tool install 'litecli[sqlcipher]'
pip install 'litecli[sqlcipher]'
```

From the fork, once the change is on its default branch:

```sh
uv tool install 'litecli[sqlcipher] @ git+https://github.com/erathaowl/litecli.git'
```

From a local checkout (tested on Linux):

```sh
uv tool install '.[sqlcipher]'
```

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

If support is missing, reinstall with the `sqlcipher` extra. It requires `sqlcipher3>=0.6.2`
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

## Docs

Visit: [litecli.com/features](https://litecli.com/features)

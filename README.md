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

Enter a nonempty password at the hidden terminal prompt. New and zero-byte files
require confirmation and are initialized immediately. Read-only mode requires an
existing, initialized database. Use `.open other.db` to switch databases: LiteCLI
asks for the new password and keeps the current database open if the switch fails.
Reconnects and background completion refreshes reuse the session password in memory.

The prompt requires a terminal even with `-e`, pipes or redirected output. For SSH,
allocate a terminal (for example, `ssh -t`). Passwords are not accepted as options,
environment variables or configuration settings. Never put passwords in SQL or URIs.
**Encryption protects the database file, not LiteCLI history, logs or exports.**
History and logs may contain SQL statements and sensitive database content.

If support is missing, reinstall with the `sqlcipher` extra. It requires `sqlcipher3>=0.6.2`
with native `set_key()` and SQLCipher 4. Linux wheels are available for common CPython
versions on x86-64 and ARM64; platforms without a matching wheel may need a compiler
and SQLCipher development libraries. Encrypted connections do not load sqlean extensions.
If authentication fails, check the password, file and cipher settings. Only default
SQLCipher 4 settings are supported, not legacy formats, custom parameters or encrypted
in-memory databases. LiteCLI does not detect, convert or migrate plaintext databases.

## Docs

Visit: [litecli.com/features](https://litecli.com/features)

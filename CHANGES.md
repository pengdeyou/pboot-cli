## 2.0.0

- Documentation and command renamed: the CLI is ``pboot-web`` (``pboot`` is the server package), importing ``pboot_web.cli``.

## 1.1.0

-   `pboot-web run` serves over Granian's RSGI interface by default, matching the
    native `__rsgi__` entry point the framework now implements. `--interface
    asgi` keeps the ASGI path: Granian when it is installed, uvicorn otherwise.
-   New options: `--interface {rsgi,asgi}`, `--runtime-threads` (Granian
    runtime threads per worker) and `--access-log` (off by default).
-   Granian loads the application per worker, so `--workers > 1` and `--reload`
    ask for an importable `--app module:app` instead of silently ignoring it.

## 1.0.0

-   The `pboot-web` command is rewritten on `argparse`, replacing `click`. The CLI
    ships as its own distribution with no runtime dependencies; `pboot-web` depends
    on it and no longer depends on `click`.
-   `AppGroup` keeps the `@app.cli.command` / `@app.cli.command("name")` API.
    Commands whose signature has `argv` (or `*args`) receive the arguments
    argparse did not consume; others take none.
-   `pboot_web.cli.testing.CliRunner` replaces `click.testing.CliRunner` in
    `PbootCliRunner`, returning an object with `exit_code`, `output` and
    `exception`.

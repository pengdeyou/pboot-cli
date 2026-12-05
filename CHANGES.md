## 1.0.0

-   The `pboot` command is rewritten on `argparse`, replacing `click`. The CLI
    ships as its own distribution with no runtime dependencies; `pboot` depends
    on it and no longer depends on `click`.
-   `AppGroup` keeps the `@app.cli.command` / `@app.cli.command("name")` API.
    Commands whose signature has `argv` (or `*args`) receive the arguments
    argparse did not consume; others take none.
-   `pboot.cli.testing.CliRunner` replaces `click.testing.CliRunner` in
    `PbootCliRunner`, returning an object with `exit_code`, `output` and
    `exception`.

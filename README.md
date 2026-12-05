# pboot-cli

The `pboot-web` command line interface, built on `argparse`.

This distribution is what `pboot-web` installs so the `pboot-web` command exists. It
has no runtime dependencies of its own: `argparse`, `importlib` and `inspect`
from the standard library are all it uses to parse arguments, find the
application and dispatch a command.

## Commands

```
pboot-web [--app MODULE:ATTR] [--debug] COMMAND
```

- `run` — serve the application with uvicorn (`--host`, `--port`, `--reload`,
  `--workers`, `--root-path`).
- `routes` — print the routing table (`--sort endpoint|methods|rule`,
  `--all-methods`).
- `shell` — an interactive shell with the application context pushed.

The application is taken from `--app`, then `PBOOT_APP`, then `app` in the
current directory.

## Application commands

Commands registered on an application are added as subcommands:

```python
@app.cli.command()
def seed():
    """Fill the database."""


@app.cli.command("echo")
def echo(argv):
    """Receives the arguments argparse did not consume."""
    print(" ".join(argv))
```

A command whose signature has `argv` (or `*args`) receives the leftover
arguments and parses them with `argparse` itself; every other command takes no
arguments. Commands run inside the application context by default.

## Testing

`pboot_web.cli.testing.CliRunner` runs a command in-process and captures its
output, so no third-party test runner is needed:

```python
from pboot_web.cli import main
from pboot_web.cli.testing import CliRunner

result = CliRunner().invoke(main, ["--app", "myapp:app", "routes"])
assert result.exit_code == 0
```

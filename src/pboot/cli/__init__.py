"""The ``pboot`` command line interface, built on :mod:`argparse`."""

from __future__ import annotations

import argparse
import contextlib
import os
import sys
import typing as t

from pboot.cli._web import web_module

from ._app import (
    NoAppException,
    ensure_cwd_importable,
    find_app_attribute,
    find_app_by_string,
    find_best_app,
    load_app,
    locate_app,
    prepare_import,
    resolve_import_string,
)
from ._commands import error, routes_command, run_command, shell_command
from ._group import AppGroup, Command

__version__ = "2.1.0"

__all__ = [
    "AppGroup",
    "Command",
    "NoAppException",
    "ScriptInfo",
    "build_parser",
    "cli",
    "ensure_cwd_importable",
    "find_app_attribute",
    "find_app_by_string",
    "find_best_app",
    "get_version",
    "load_app",
    "load_dotenv",
    "locate_app",
    "main",
    "prepare_import",
    "resolve_import_string",
    "show_server_banner",
    "with_appcontext",
]

_TRUE = {"1", "true", "yes", "on"}


class _VersionAction(argparse.Action):
    """``--version``, printed in the ``pboot, version X`` form."""

    def __init__(self, option_strings: t.Sequence[str], dest: str, **kwargs: t.Any) -> None:
        super().__init__(option_strings, dest, nargs=0, **kwargs)

    def __call__(self, parser: argparse.ArgumentParser, namespace: t.Any, values: t.Any, option_string: str | None = None) -> t.NoReturn:
        parser.exit(0, f"pboot, version {get_version()}\n")


class ScriptInfo:
    """Holds the information about the application a command runs against."""

    def __init__(
        self,
        app_import_path: str | None = None,
        app: t.Any = None,
        set_debug_flag: bool = True,
    ) -> None:
        self.app_import_path = app_import_path
        self.app = app
        self.set_debug_flag = set_debug_flag
        self._loaded_app: t.Any = None

    def load_app(self) -> t.Any:
        """Load the application, once."""
        if self._loaded_app is not None:
            return self._loaded_app

        if self.app is not None:
            self._loaded_app = self.app
        elif self.app_import_path:
            self._loaded_app = load_app(self.app_import_path)

        return self._loaded_app

    def load_dotenv(self) -> bool:
        """Load the ``.env`` file."""
        get_load_dotenv = web_module('helpers').get_load_dotenv

        if not get_load_dotenv():
            return False

        return load_dotenv()


def with_appcontext(f: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
    """Wrap a command so it runs inside the application context."""
    f.with_appcontext = True  # type: ignore[attr-defined]
    return f


def load_dotenv(path: str | os.PathLike[str] | None = None, stream: t.IO[str] | None = None) -> bool:
    """Load the ``.env`` file, when python-dotenv is installed."""
    try:
        from dotenv import load_dotenv as _load_dotenv
    except ImportError:
        return False

    return bool(_load_dotenv(path, stream=stream))


def get_version() -> str:
    """Return the version of the framework the CLI ships with."""
    try:
        __version__ = web_module('_internal.version').__version__
    except Exception:  # pragma: no cover
        try:
            from importlib.metadata import version
        except ImportError:  # pragma: no cover
            return "0.0.0"
        return version("pboot")

    return __version__


def show_server_banner(debug: bool, app_import_path: str | None) -> None:
    """Print the banner shown when the server starts."""
    if app_import_path is not None:
        message = f" * Serving Pboot app {app_import_path!r}"
    else:
        message = " * Serving Pboot app"

    if debug:
        message += " (debug mode)"

    print(message)


def _use_utf8_output() -> None:
    """Force UTF-8 on the console streams."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)

        if reconfigure is None:  # pragma: no cover
            continue

        try:
            reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover
            pass


def _common_options() -> argparse.ArgumentParser:
    """Options accepted both before and after the subcommand."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--app",
        dest="import_name",
        metavar="MODULE:ATTR",
        default=argparse.SUPPRESS,
        help="The application to load, in the form 'module:attribute'.",
    )
    common.add_argument(
        "--debug",
        dest="debug",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Run with debug mode.",
    )
    common.add_argument(
        "--no-debug",
        dest="debug",
        action="store_false",
        default=argparse.SUPPRESS,
        help="Run without debug mode.",
    )
    return common


def build_parser(app: t.Any = None, prog: str = "pboot") -> argparse.ArgumentParser:
    """Build the argument parser, including the application's own commands."""
    common = _common_options()
    parser = argparse.ArgumentParser(
        prog=prog,
        description="The Pboot command line interface.",
        parents=[common],
    )
    parser.add_argument("--version", action=_VersionAction, help="Show the version and exit.")

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    run = subparsers.add_parser(
        "run",
        help="Run the application.",
        description="Run the application on the pboot server, RSGI by default.",
        parents=[common],
    )
    run.add_argument("--host", default="127.0.0.1", help="The interface to bind to.")
    run.add_argument("--port", type=int, default=8000, help="The port to bind to.")
    run.add_argument("--reload", action="store_true", help="Reload on code changes.")
    run.add_argument("--workers", type=int, default=None, help="Number of worker processes.")
    run.add_argument("--root-path", default="", help="The URL prefix the application is served from.")
    run.add_argument(
        "--interface",
        choices=["rsgi", "asgi", "wsgi"],
        default="rsgi",
        help=(
            "Server interface: rsgi (native protocol), asgi, or wsgi"
            " (a WSGI adapter for gunicorn sync / waitress style deployments)."
        ),
    )
    run.add_argument(
        "--runtime-threads",
        type=int,
        default=1,
        help="Server runtime threads per worker.",
    )
    run.add_argument(
        "--access-log",
        action="store_true",
        help="Log every request (off by default).",
    )
    run.set_defaults(_builtin=run_command)

    routes = subparsers.add_parser(
        "routes",
        help="Show the registered routes.",
        description="Show the registered routes.",
        parents=[common],
    )
    routes.add_argument("--sort", "-s", choices=["endpoint", "methods", "rule"], default="endpoint")
    routes.add_argument("--all-methods", "-a", action="store_true", help="Show every HTTP method.")
    routes.set_defaults(_builtin=routes_command)

    shell = subparsers.add_parser(
        "shell",
        help="Run a shell in the application context.",
        description="Run a shell in the application context.",
        parents=[common],
    )
    shell.set_defaults(_builtin=shell_command)

    if app is not None:
        app_group = getattr(app, "cli", None)

        if isinstance(app_group, AppGroup):
            for name, command in app_group.commands.items():
                sub = subparsers.add_parser(
                    name,
                    help=command.help.splitlines()[0] if command.help else None,
                    description=command.help or None,
                    parents=[common],
                )
                sub.set_defaults(_command=command)

    return parser


def _prescan_app(argv: t.Sequence[str]) -> str | None:
    """Find ``--app`` before the parser exists.

    The application's own commands have to be known while building the
    subparsers, so the value is read in a first pass.
    """
    for index, argument in enumerate(argv):
        if argument == "--app" and index + 1 < len(argv):
            return argv[index + 1]

        if argument.startswith("--app="):
            return argument.partition("=")[2]

    return None


def _resolve_debug(ns: argparse.Namespace) -> bool:
    value = getattr(ns, "debug", None)

    if value is not None:
        return bool(value)

    env = os.environ.get("PBOOT_DEBUG", "")
    return env.strip().lower() in _TRUE


def main(argv: t.Sequence[str] | None = None, prog: str = "pboot") -> int:
    """Entry point of the ``pboot`` command.

    :return: The process exit code.
    """
    _use_utf8_output()

    args = list(sys.argv[1:] if argv is None else argv)
    import_name = _prescan_app(args) or os.environ.get("PBOOT_APP") or None

    app = None
    load_error: NoAppException | None = None

    if import_name:
        try:
            app = load_app(import_name)
        except NoAppException as e:
            load_error = e

    parser = build_parser(app, prog=prog)

    try:
        ns, extras = parser.parse_known_args(args)
    except SystemExit as e:  # --help / --version / usage errors
        return int(e.code or 0)

    ns.import_name = getattr(ns, "import_name", None) or import_name
    ns.debug = _resolve_debug(ns)

    command = getattr(ns, "command", None)

    if command is None:
        parser.print_help()
        return 2

    builtin = getattr(ns, "_builtin", None)

    if builtin is not None:
        if extras:
            return error(f"unrecognized arguments: {' '.join(extras)}")

        if app is None:
            return error(
                str(load_error)
                if load_error is not None
                else "Could not locate a Pboot application. Use the '--app' option, or set the PBOOT_APP environment variable."
            )

        return builtin(app, ns)

    command_obj: Command = getattr(ns, "_command")

    if app is None:
        return error(str(load_error) if load_error else "Could not locate a Pboot application.")

    return _run_app_command(app, command_obj, extras)


def _run_app_command(app: t.Any, command: Command, argv: list[str]) -> int:
    """Call a command registered with ``@app.cli.command()``."""
    if command.takes_argv:
        call: t.Callable[[], t.Any] = lambda: command.func(argv)  # noqa: E731
    elif argv:
        return error(f"{command.name} does not take arguments: {' '.join(argv)}")
    else:
        call = command.func

    if command.with_appcontext and hasattr(app, "app_context"):
        with app.app_context():
            result = call()
    else:
        result = call()

    return int(result) if isinstance(result, int) else 0


#: The entry point of the ``pboot`` command.
cli = main


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
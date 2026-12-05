"""The built-in subcommands: ``run``, ``routes`` and ``shell``."""

from __future__ import annotations

import sys
import typing as t

from ._app import NoAppException, resolve_import_string

if t.TYPE_CHECKING:  # pragma: no cover
    from pboot.core.app import Pboot

__all__ = ["error", "run_command", "routes_command", "shell_command"]


def error(message: str) -> int:
    """Report a command failure the way the CLI has always done."""
    print(f"Error: {message}", file=sys.stderr)
    return 1


def run_command(app: Pboot, ns: t.Any) -> int:
    """Run the application with an ASGI server."""
    try:
        import uvicorn
    except ImportError:  # pragma: no cover
        return error('The "uvicorn" package is required. Install it with "pip install pboot[standard]".')

    root_path = getattr(ns, "root_path", "") or ""

    if root_path:
        app.root_path = root_path

    if getattr(ns, "debug", None):
        app.debug = True

    print(f" * Running on http://{ns.host}:{ns.port}{root_path}")

    if ns.reload:
        import_string = getattr(ns, "import_name", None)

        if not import_string:
            return error("Reloading requires the application to be importable by name.")

        try:
            import_string, is_factory = resolve_import_string(import_string)
        except NoAppException as e:
            return error(str(e))

        uvicorn.run(import_string, host=ns.host, port=ns.port, reload=True, workers=ns.workers, factory=is_factory)
    else:
        uvicorn.run(app, host=ns.host, port=ns.port, workers=ns.workers)

    return 0


def routes_command(app: Pboot, ns: t.Any) -> int:
    """Print the registered routes."""
    from pboot.core.routing import iter_route_contexts

    rows: list[tuple[str, str, str]] = []

    for context in iter_route_contexts(app.router.routes):
        path = context.path

        if not path:
            continue

        methods = sorted(getattr(context.original_route, "methods", None) or [])
        name = context.name or ""

        if ns.all_methods:
            shown = methods
        else:
            shown = [m for m in methods if m not in {"HEAD", "OPTIONS"}] or methods

        for method in shown:
            rows.append((method, path, name))

    if ns.sort == "methods":
        rows.sort(key=lambda row: (row[0], row[1]))
    elif ns.sort == "rule":
        rows.sort(key=lambda row: (row[1], row[0]))
    else:
        rows.sort(key=lambda row: (row[2], row[1]))

    widths = [max((len(row[i]) for row in rows), default=0) for i in range(3)]

    for method, path, name in rows:
        print(f"{method:<{widths[0]}}  {path:<{widths[1]}}  {name:<{widths[2]}}")

    return 0


def shell_command(app: Pboot, ns: t.Any) -> int:
    """Start an interactive shell with the application context pushed."""
    import code

    with app.app_context():
        banner = (
            f"Python {sys.version} on {sys.platform}\n"
            f"App: {app.name}\n"
            f"App path: {app.app_root_path}\n"
        )
        code.interact(banner=banner, local=app.make_shell_context())

    return 0
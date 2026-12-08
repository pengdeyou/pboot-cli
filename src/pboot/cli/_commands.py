"""The built-in subcommands: ``run``, ``routes`` and ``shell``."""

from __future__ import annotations

import importlib
import sys
import typing as t

from pboot.cli._web import web_module

from ._app import NoAppException, resolve_import_string

if t.TYPE_CHECKING:  # pragma: no cover
    Pboot = web_module('app').Pboot

__all__ = ["error", "run_command", "routes_command", "shell_command"]


def error(message: str) -> int:
    """Report a command failure the way the CLI has always done."""
    print(f"Error: {message}", file=sys.stderr)
    return 1


def run_command(app: Pboot, ns: t.Any) -> int:
    """Run the application: RSGI on Granian unless another interface is asked for.

    RSGI is the default because it is the interface pboot implements natively:
    the request never gets wrapped in ASGI messages, and the response is a
    single ``proto.response_*`` call.
    """
    interface = (getattr(ns, "interface", None) or "rsgi").lower()
    root_path = getattr(ns, "root_path", "") or ""

    if root_path:
        app.root_path = root_path

    if getattr(ns, "debug", None):
        app.debug = True

    print(f" * Running on http://{ns.host}:{ns.port}{root_path} ({interface})")

    if interface == "rsgi":
        return _run_server(app, ns, interface)

    if interface == "wsgi":
        return _run_wsgi(app, ns)

    return _run_asgi(app, ns)


def _import_target(ns: t.Any) -> tuple[str | None, bool]:
    """The ``module:attribute`` string Granian needs, and whether it is a factory."""
    import_string = getattr(ns, "import_name", None)

    if not import_string:
        return None, False

    try:
        return resolve_import_string(import_string)
    except NoAppException as e:
        print(f"Warning: {e}", file=sys.stderr)
        return None, False


_SERVER_BACKENDS = (
    # pboot 7 起运行时是 ``pboot.server``；3.x~6.x 叫 ``pboot_server``。
    ("pboot.server", "Pboot"),
    ("pboot_server", "Pboot"),
    ("granian", "Granian"),
)


def _server_backend() -> tuple[t.Any, t.Any, t.Any] | tuple[None, None, None]:
    """Resolve the RSGI server: the ``pboot`` server first, Granian second."""
    for module_name, class_name in _SERVER_BACKENDS:
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            continue

        try:
            interfaces = importlib.import_module(f"{module_name}.constants").Interfaces
        except (ImportError, AttributeError):
            continue

        server = getattr(module, class_name, None)
        if server is None:
            continue

        return module, server, interfaces

    return None, None, None


def _run_server(app: Pboot, ns: t.Any, interface: str) -> int:
    _module, Server, Interfaces = _server_backend()

    if Server is None:
        return error(
            'RSGI serving needs the "pboot" runtime: install it with "pip install pboot".'
        )

    target, factory = _import_target(ns)
    workers = ns.workers or 1
    reload = bool(ns.reload)

    if target is None and (workers > 1 or reload):
        return error(
            "The server loads the application once per worker: pass --app module:app"
            " when running with --workers or --reload."
        )

    # 没有导入串时（应用是进程内对象）只能单进程，用 loader 直接交出去。
    loader = (lambda _target: app) if target is None else None

    server = Server(
        target=target or "app:app",
        address=ns.host,
        port=ns.port,
        interface=Interfaces.RSGI if interface == "rsgi" else Interfaces.ASGI,
        workers=workers,
        runtime_threads=getattr(ns, "runtime_threads", 1) or 1,
        url_path_prefix=(getattr(ns, "root_path", "") or None),
        reload=reload,
        factory=factory,
        log_access=bool(getattr(ns, "access_log", False)),
    )

    try:
        server.serve(target_loader=loader)
    except KeyboardInterrupt:  # pragma: no cover - 交互式中断
        pass

    return 0


def _run_wsgi(app: Pboot, ns: t.Any) -> int:
    """WSGI 接口：把应用包成 PEP 3333 可调用对象，交给标准库的线程化服务器。

    生产上应该用 gunicorn 的 sync worker 或 waitress（``gunicorn -w 4 wsgi:application``），
    这条命令只负责让 ``run --interface wsgi`` 本地能起、行为和文档一致。
    """
    workers = getattr(ns, "workers", None)
    if workers and workers > 1:
        return error(
            "The WSGI dev server runs a single process: use gunicorn or waitress"
            " for multiple workers."
        )

    if getattr(ns, "reload", False):
        return error("--reload is not supported with --interface wsgi.")

    from socketserver import ThreadingMixIn
    from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

    try:
        wsgi_module = t.cast(t.Any, web_module("wsgi"))
        adapter = wsgi_module.wsgi_app(app)
    except (ImportError, AttributeError):
        return error(
            'The installed pboot-web has no WSGI adapter: upgrade to pboot-web >= 7.2.'
        )

    access_log = bool(getattr(ns, "access_log", False))

    class Server(ThreadingMixIn, WSGIServer):
        daemon_threads = True

    class Handler(WSGIRequestHandler):
        def log_message(self, format: str, *args: t.Any) -> None:
            if access_log:
                super().log_message(format, *args)

    httpd = make_server(ns.host, ns.port, adapter, server_class=Server, handler_class=Handler)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:  # pragma: no cover - 交互式中断
        pass
    finally:
        httpd.server_close()

    return 0


def _run_asgi(app: Pboot, ns: t.Any) -> int:
    """ASGI serving: the pboot/Granian server when installed, uvicorn otherwise."""
    _module, Server, _interfaces = _server_backend()

    if Server is not None:
        return _run_server(app, ns, "asgi")

    try:
        import uvicorn
    except ImportError:  # pragma: no cover
        return error(
            'Serving needs the "pboot" server (RSGI/ASGI) or "uvicorn" (ASGI).'
            ' Install one with "pip install pboot[standard]".'
        )

    root_path = getattr(ns, "root_path", "") or ""
    ns.import_name = getattr(ns, "import_name", None)

    if ns.reload:
        import_string = getattr(ns, "import_name", None)

        if not import_string:
            return error("Reloading requires the application to be importable by name.")

        try:
            import_string, is_factory = resolve_import_string(import_string)
        except NoAppException as e:
            return error(str(e))

        uvicorn.run(
            import_string,
            host=ns.host,
            port=ns.port,
            reload=True,
            workers=ns.workers,
            factory=is_factory,
        )
    else:
        uvicorn.run(app, host=ns.host, port=ns.port, workers=ns.workers)

    return 0


def routes_command(app: Pboot, ns: t.Any) -> int:
    """Print the registered routes."""
    iter_route_contexts = web_module('routing').iter_route_contexts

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

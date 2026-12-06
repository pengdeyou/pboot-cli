"""Finding and loading the application a command should run against."""

from __future__ import annotations

import importlib
import os
import sys
import typing as t

from pboot.cli._web import web_module

if t.TYPE_CHECKING:  # pragma: no cover
    from pboot.web.app import Pboot


class NoAppException(Exception):
    """Raised when no application could be found."""

    exit_code = 2


def _app_class() -> type:
    """Import ``Pboot`` lazily.

    This distribution deliberately does not depend on pboot at import time:
    pboot depends on it, and both live in the same ``pboot`` namespace.
    """
    return web_module('app').Pboot


def find_best_app(module: t.Any) -> Pboot:
    """Find the best application in the given module.

    The module must expose ``app``, ``application``, a ``Pboot`` subclass, or
    a zero-argument callable returning one.
    """
    Pboot = _app_class()
    candidates: list[t.Any] = []

    for name in ("app", "application"):
        candidate = getattr(module, name, None)

        if candidate is None:
            continue

        if isinstance(candidate, Pboot):
            return candidate

        if isinstance(candidate, type) and issubclass(candidate, Pboot):
            return candidate()

        candidates.append(candidate)

    for candidate in candidates:
        if callable(candidate):
            try:
                app = candidate()
            except TypeError:  # pragma: no cover
                continue

            if isinstance(app, Pboot):
                return app

    for name in dir(module):
        candidate = getattr(module, name, None)

        if isinstance(candidate, Pboot):
            return candidate

    raise NoAppException(
        "Failed to find a Pboot application in the given module. Use"
        " 'Pboot(__name__)' or name the application 'app'."
    )


def prepare_import(path: str) -> str:
    """Normalize the ``--app`` value to an import string."""
    path = path.replace("\\", "/")

    if path.startswith("."):
        raise NoAppException(
            "The app path must not start with a '.', it must be an import"
            " path such as 'myapp.app:app'."
        )

    if ":" in path:
        module, _, attr = path.partition(":")

        if not module or not attr:
            raise NoAppException("The app path must be in the form 'module:attribute' or 'module'.")

        return f"{module}:{attr}"

    return path


def ensure_cwd_importable() -> None:
    """Make the current working directory importable.

    Console scripts do not put the working directory on ``sys.path``, so
    ``pboot --app app routes`` would not find ``app.py`` otherwise.
    """
    cwd = os.getcwd()

    if cwd not in sys.path:
        sys.path.insert(0, cwd)


def find_app_attribute(module: t.Any) -> str:
    """Find the name of the application attribute in the given module."""
    Pboot = _app_class()

    for name in ("app", "application"):
        if isinstance(getattr(module, name, None), Pboot):
            return name

    for name in dir(module):
        if isinstance(getattr(module, name, None), Pboot):
            return name

    raise NoAppException(
        "Failed to find a Pboot application in the given module. Use"
        " 'Pboot(__name__)' or name the application 'app'."
    )


def resolve_import_string(import_string: str) -> tuple[str, bool]:
    """Normalize an import string to ``module:attribute``.

    :return: The import string and whether the attribute looks like a factory.
    """
    Pboot = _app_class()

    ensure_cwd_importable()

    module_name, _, attr_name = import_string.partition(":")

    if attr_name:
        module = importlib.import_module(module_name)
        candidate = getattr(module, attr_name, None)
        is_factory = not isinstance(candidate, Pboot) and callable(candidate)
        return import_string, is_factory

    module = importlib.import_module(module_name)
    attr_name = find_app_attribute(module)
    return f"{module_name}:{attr_name}", False


def load_app(import_string: str) -> Pboot:
    """Load the application from the given import string."""
    ensure_cwd_importable()

    import_string = prepare_import(import_string)
    module_name, _, attr_name = import_string.partition(":")

    try:
        module = importlib.import_module(module_name)
    except ImportError as e:
        raise NoAppException(f"Could not import {module_name!r}: {e}") from None

    if not attr_name:
        return find_best_app(module)

    try:
        app = getattr(module, attr_name)
    except AttributeError:
        raise NoAppException(f"Failed to find attribute {attr_name!r} in {module_name!r}.") from None

    if isinstance(app, type):
        app = app()

    if not hasattr(app, "router"):
        raise NoAppException(f"{import_string!r} does not look like a Pboot application.")

    return t.cast("Pboot", app)


def locate_app(module: t.Any) -> Pboot | None:
    """Find the application in the given module, if there is one."""
    Pboot = _app_class()

    for name in ("app", "application"):
        candidate = getattr(module, name, None)

        if isinstance(candidate, Pboot):
            return candidate

        if isinstance(candidate, type) and issubclass(candidate, Pboot):
            return candidate()

    return None


def find_app_by_string(module: t.Any, app_name: str) -> Pboot | None:
    """Find the application in the module by attribute name."""
    Pboot = _app_class()
    candidate = getattr(module, app_name, None)

    if isinstance(candidate, Pboot):
        return candidate

    if isinstance(candidate, type) and issubclass(candidate, Pboot):
        return candidate()

    return None
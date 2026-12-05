"""Application command groups, the argparse counterpart of ``app.cli``."""

from __future__ import annotations

import inspect
import typing as t
from dataclasses import dataclass

__all__ = ["AppGroup", "Command"]


@dataclass
class Command:
    """A command registered on an application.

    ``takes_argv`` commands receive the arguments that argparse did not
    consume (``def seed(argv): ...``), everything else is called with no
    arguments. That keeps the decorator free of a CLI framework.
    """

    name: str
    func: t.Callable[..., t.Any]
    help: str = ""
    with_appcontext: bool = True
    takes_argv: bool = False
    is_group: bool = False


def _accepts_argv(func: t.Callable[..., t.Any]) -> bool:
    try:
        parameters = inspect.signature(func).parameters.values()
    except (TypeError, ValueError):  # pragma: no cover
        return False

    for parameter in parameters:
        if parameter.name == "argv" or parameter.kind is parameter.VAR_POSITIONAL:
            return True

    return False


class AppGroup:
    """Holds the commands an application exposes to the ``pboot`` command."""

    def __init__(self, name: str | None = None) -> None:
        self.name = name
        self.commands: dict[str, Command] = {}

    def add_command(self, command: Command, name: str | None = None) -> Command:
        self.commands[name or command.name] = command
        return command

    def command(self, *args: t.Any, **kwargs: t.Any) -> t.Any:
        """Register a command.

        Usable as ``@app.cli.command``, ``@app.cli.command()`` or
        ``@app.cli.command("seed")``.
        """
        name = kwargs.pop("name", None)
        help_text = kwargs.pop("help", None)
        with_appcontext = kwargs.pop("with_appcontext", True)

        if kwargs:
            raise TypeError(f"Unexpected keyword arguments: {', '.join(sorted(kwargs))}")

        func: t.Callable[..., t.Any] | None = None

        if len(args) == 1 and callable(args[0]):
            func = args[0]
        elif len(args) == 1 and isinstance(args[0], str):
            name = args[0]
        elif len(args) > 1:
            raise TypeError("command() takes at most one positional argument")

        def decorator(f: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
            command = Command(
                name=name or f.__name__.replace("_", "-"),
                func=f,
                help=help_text or inspect.getdoc(f) or "",
                with_appcontext=with_appcontext,
                takes_argv=_accepts_argv(f),
            )
            self.add_command(command)
            return f

        return decorator(func) if func is not None else decorator

    def group(self, *args: t.Any, **kwargs: t.Any) -> t.Any:
        """Register a command that is conceptually a subgroup.

        Nested groups are not supported; the command is registered flat under
        its own name so the call sites stay familiar.
        """
        kwargs.setdefault("with_appcontext", True)
        decorator = self.command(*args, **kwargs)
        return decorator
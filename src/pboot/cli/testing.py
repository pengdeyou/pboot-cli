"""A CLI test runner, so testing pboot commands needs no extra package."""

from __future__ import annotations

import contextlib
import io
import os
import shlex
import sys
import typing as t

__all__ = ["CliResult", "CliRunner"]


class CliResult:
    """The outcome of :meth:`CliRunner.invoke`."""

    def __init__(
        self,
        exit_code: int,
        output: str,
        exception: BaseException | None = None,
        return_value: t.Any = None,
    ) -> None:
        self.exit_code = exit_code
        self.output = output
        self.stdout = output
        self.exception = exception
        self.return_value = return_value

    @property
    def exc_info(self) -> tuple[type[BaseException], BaseException, t.Any] | None:
        if self.exception is None:
            return None
        return type(self.exception), self.exception, self.exception.__traceback__

    def __repr__(self) -> str:  # pragma: no cover
        return f"<CliResult exit_code={self.exit_code} output={self.output!r}>"


class CliRunner:
    """Runs a CLI entry point in-process and captures what it printed."""

    def __init__(
        self,
        charset: str = "utf-8",
        env: dict[str, str | None] | None = None,
        echo_stdin: bool = False,
        catch_exceptions: bool = True,
    ) -> None:
        self.charset = charset
        self.env = env or {}
        self.echo_stdin = echo_stdin
        self.catch_exceptions = catch_exceptions

    def invoke(
        self,
        cli: t.Callable[..., t.Any],
        args: str | t.Sequence[str] | None = None,
        **kwargs: t.Any,
    ) -> CliResult:
        """Run ``cli`` with ``args`` and return its result."""
        argv = shlex.split(args) if isinstance(args, str) else list(args or [])

        saved_env = {key: os.environ.get(key) for key in self.env}

        for key, value in self.env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

        stream = io.StringIO()
        exit_code = 0
        exception: BaseException | None = None
        return_value: t.Any = None

        try:
            with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
                try:
                    return_value = cli(argv)
                    exit_code = int(return_value) if isinstance(return_value, int) else 0
                except SystemExit as e:
                    code = e.code
                    exit_code = int(code) if isinstance(code, int) else (0 if code is None else 1)
                except BaseException as e:  # noqa: BLE001
                    if not self.catch_exceptions:
                        raise
                    exception = e
                    exit_code = 1
        finally:
            for key, value in saved_env.items():
                if value is not None:
                    os.environ[key] = value

        return CliResult(exit_code, stream.getvalue(), exception, return_value)

    def isolated_filesystem(self, temp_dir: str | None = None) -> t.ContextManager[str]:  # pragma: no cover
        """A convenience wrapper kept for symmetry with other runners."""
        return _IsolatedFilesystem(temp_dir)


class _IsolatedFilesystem:  # pragma: no cover
    def __init__(self, temp_dir: str | None = None) -> None:
        import tempfile

        self._temp_dir = temp_dir
        self._previous: str | None = None

    def __enter__(self) -> str:
        import tempfile

        self._previous = os.getcwd()
        self._path = self._temp_dir or tempfile.mkdtemp()
        os.chdir(self._path)
        with contextlib.suppress(KeyError):
            sys.path.remove(self._previous)
        return self._path

    def __exit__(self, *args: t.Any) -> None:
        if self._previous is not None:
            os.chdir(self._previous)
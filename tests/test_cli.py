"""Tests for the argparse-based CLI."""

from __future__ import annotations

import sys
import textwrap

import pytest

from pboot_web.cli import NoAppException, load_app, main, prepare_import
from pboot_web.cli.testing import CliRunner


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def app_module(tmp_path, monkeypatch) -> str:
    """A package that exposes ``app`` plus one command of its own."""
    package = tmp_path / "apppkg"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "main.py").write_text(
        textwrap.dedent(
            """
            from pboot_web import Pboot

            app = Pboot(__name__, flask_context=True)


            @app.route("/")
            async def index():
                return "index"


            @app.cli.command()
            def seed():
                print("seeding")


            @app.cli.command("echo")
            def echo(argv):
                print(" ".join(argv))
            """
        ),
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    return "apppkg.main"


def test_help(runner: CliRunner) -> None:
    result = runner.invoke(main, ["--help"])
    assert result.exit_code == 0
    for command in ("run", "routes", "shell"):
        assert command in result.output


def test_short_help_flag(runner: CliRunner) -> None:
    assert runner.invoke(main, ["-h"]).exit_code == 0


def test_version(runner: CliRunner) -> None:
    result = runner.invoke(main, ["--version"])
    assert result.exit_code == 0
    assert result.output.startswith("pboot, version ")


def test_no_command_prints_help(runner: CliRunner) -> None:
    result = runner.invoke(main, [])
    assert result.exit_code == 2
    assert "usage: pboot" in result.output


def test_routes_lists_routes(runner: CliRunner, app_module: str) -> None:
    result = runner.invoke(main, ["--app", app_module, "routes"])
    assert result.exit_code == 0, result.output
    assert "/" in result.output
    assert "index" in result.output


def test_routes_all_methods(runner: CliRunner, app_module: str) -> None:
    result = runner.invoke(main, ["--app", app_module, "routes", "-a", "-s", "rule"])
    assert result.exit_code == 0
    assert "HEAD" in result.output


def test_app_option_after_subcommand(runner: CliRunner, app_module: str) -> None:
    result = runner.invoke(main, ["routes", "--app", app_module])
    assert result.exit_code == 0, result.output
    assert "index" in result.output


def test_missing_app_is_reported(runner: CliRunner) -> None:
    result = runner.invoke(main, ["routes"])
    assert result.exit_code == 1
    assert "Could not locate a Pboot application" in result.output


def test_unknown_module_is_reported(runner: CliRunner) -> None:
    result = runner.invoke(main, ["--app", "no_such_module_here", "routes"])
    assert result.exit_code == 1
    assert "Could not import" in result.output


def test_app_command_runs(runner: CliRunner, app_module: str) -> None:
    result = runner.invoke(main, ["--app", app_module, "seed"])
    assert result.exit_code == 0, result.output
    assert "seeding" in result.output


def test_app_command_receives_argv(runner: CliRunner, app_module: str) -> None:
    result = runner.invoke(main, ["--app", app_module, "echo", "hello", "world"])
    assert result.exit_code == 0, result.output
    assert "hello world" in result.output


def test_app_commands_appear_in_help(runner: CliRunner, app_module: str) -> None:
    result = runner.invoke(main, ["--app", app_module, "--help"])
    assert result.exit_code == 0
    assert "seed" in result.output
    assert "echo" in result.output


def test_prepare_import_rejects_relative_path() -> None:
    with pytest.raises(NoAppException):
        prepare_import("./app.py")


def test_prepare_import_normalizes_module_path() -> None:
    assert prepare_import("apppkg.main:app") == "apppkg.main:app"


def test_load_app_missing_attribute(app_module: str) -> None:
    with pytest.raises(NoAppException):
        load_app(f"{app_module}:missing")


def test_load_app_from_module(app_module: str) -> None:
    app = load_app(app_module)
    assert app.name == "apppkg.main"


def test_env_var_selects_app(app_module: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PBOOT_APP", app_module)
    result = CliRunner().invoke(main, ["seed"])
    assert result.exit_code == 0, result.output
    assert "seeding" in result.output


def test_console_entry_point_is_importable() -> None:
    from pboot_web.cli import cli

    assert cli is main
    assert "pboot_web.cli" in sys.modules
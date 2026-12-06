"""定位 pboot-web 里的框架模块。

pboot-web 7 起框架主体从 ``pboot.core`` 改名成 ``pboot.web``，但 CLI 是一个
独立发行版，可能被装在老的 pboot-web 上。这里统一做一次新旧名字的回退，
调用方只管 ``web_module("app")``。
"""

from __future__ import annotations

import importlib


def web_module(name: str) -> object:
    """返回 ``pboot.web.<name>``，老版本上是 ``pboot.core.<name>``。"""
    try:
        return importlib.import_module(f"pboot.web.{name}")
    except ModuleNotFoundError as exc:
        if not (exc.name or "").startswith("pboot.web"):
            raise
        return importlib.import_module(f"pboot.core.{name}")

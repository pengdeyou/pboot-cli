## 2.0.2

-   补 ``py.typed``：之前 wheel 里没有这个标记，下游（pboot-web 的 mypy）会把
    ``pboot.cli`` 当成「已安装但没类型信息」直接跳过。

## 2.0.0

-   Command and documentation renamed: the CLI is ``pboot-web`` and the module
    is ``pboot.cli``.
-   Serves over RSGI by default, with ASGI fallback; ``--reload``, worker count
    and the dev/prod profiles behave as before.

_This changelog starts at the current major release; earlier numbering is retired._

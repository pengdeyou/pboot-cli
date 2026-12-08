## 2.1.0

-   ``run --interface wsgi``：把应用包成 PEP 3333 可调用对象（``pboot.web.wsgi``），
    用标准库 ``wsgiref`` 的线程化服务器起。之前文档里写了 ``wsgi``，argparse 的
    ``choices`` 里只有 rsgi/asgi，传进去直接报 invalid choice。
-   这条命令只服务本地调试：单进程、HTTP/1.0；``--workers`` 大于 1、``--reload``
    会明确报错，生产用 gunicorn sync worker 或 waitress 加载 ``wsgi:application``。
-   装了没有 WSGI 适配器的旧 pboot-web（< 7.2）时给一句可执行的升级提示，而不是
    ``AttributeError``。
-   新增三条用例：``--interface wsgi`` 真的走 WSGI 分支（不是退回 ASGI）、多 worker
    被拒、未知接口被 argparse 拒。

## 2.0.2

-   补 ``py.typed``：之前 wheel 里没有这个标记，下游（pboot-web 的 mypy）会把
    ``pboot.cli`` 当成「已安装但没类型信息」直接跳过。

## 2.0.0

-   Command and documentation renamed: the CLI is ``pboot-web`` and the module
    is ``pboot.cli``.
-   Serves over RSGI by default, with ASGI fallback; ``--reload``, worker count
    and the dev/prod profiles behave as before.

_This changelog starts at the current major release; earlier numbering is retired._

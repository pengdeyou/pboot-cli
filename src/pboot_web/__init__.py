"""Namespace shim for source checkouts.

The wheel only ships ``pboot/cli``; this file exists so ``import pboot_web.cli``
works when ``src`` is on ``sys.path`` without an install. It is excluded from
the built distribution, so it never shadows the real ``pboot`` package.
"""

import pkgutil

__path__ = pkgutil.extend_path(__path__, __name__)

"""Module entry point: ``python -m zzzforge``.

Errors the engine raises deliberately are printed as one line: a bad argument is
a user mistake, not a crash worth a traceback.
"""

import sys

from .cli import main
from .dataset import DatasetError
from .errors import ValidationError

try:
    raise SystemExit(main())
except ValidationError as exc:
    print(f"error: {exc}", file=sys.stderr)
    if exc.hint:
        print(f"hint: {exc.hint}", file=sys.stderr)
    raise SystemExit(2) from None
except DatasetError as exc:
    print(f"error: {exc}", file=sys.stderr)
    raise SystemExit(2) from None

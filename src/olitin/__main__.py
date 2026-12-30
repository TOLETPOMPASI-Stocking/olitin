"""Allow `python -m olitin`."""

import sys

from olitin.main import main

if __name__ == "__main__":
    sys.exit(main())

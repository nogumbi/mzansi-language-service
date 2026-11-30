"""Run the service: ``python -m mzansi_lang [--host HOST] [--port PORT]``."""

from __future__ import annotations

import argparse
import logging
import sys

import uvicorn

from .domain import JavaNotAvailableError
from .main import create_app


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Mzansi Language Service.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    try:
        app = create_app()
    except (JavaNotAvailableError, ValueError) as exc:
        print(f"Cannot start the Mzansi Language Service: {exc}", file=sys.stderr)
        return 1

    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())

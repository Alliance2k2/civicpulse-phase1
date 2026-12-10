"""Run the initial pipeline stub with python -m civicpulse."""

import sys


def main() -> int:
    if sys.version_info < (3, 11):
        print("CivicPulse requires Python 3.11 or newer.", file=sys.stderr)
        return 1
    print("CivicPulse pipeline stub completed successfully. No data processed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

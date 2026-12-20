"""Run an eval from the command line, e.g. `python -m app.evals placeholder` (from backend/).

Exits 0 if every score meets its minimum, 1 if any is below it (so CI fails), and 2 if
the suite can't run at all (a bad dataset, or a crash in the runner itself).
"""

import argparse
import sys
import traceback

from app.config import get_settings
from app.evals.runner import format_report, run_suite
from app.evals.suite import DatasetError
from app.evals.suites import SUITES
from app.gateway.tracing import langfuse_client_from_settings
from app.logging_config import configure_logging


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.evals", description="Run an eval suite.")
    parser.add_argument("suite", choices=sorted(SUITES), help="which eval suite to run")
    args = parser.parse_args(argv)

    configure_logging()
    langfuse = langfuse_client_from_settings(get_settings())
    try:
        report = run_suite(SUITES[args.suite], langfuse)
    except DatasetError as error:
        print(f"Eval {args.suite} could not run: {error}", file=sys.stderr)
        return 2
    except Exception:
        traceback.print_exc()
        print(f"Eval {args.suite} could not run: the runner crashed", file=sys.stderr)
        return 2
    finally:
        if langfuse:
            langfuse.flush()  # send the run's traces and scores before the process exits

    print(format_report(report))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())

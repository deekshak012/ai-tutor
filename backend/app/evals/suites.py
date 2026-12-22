"""Every eval suite the runner can run, by name. Each new workflow eval is added here."""

from app.evals import courses, placeholder
from app.evals.suite import EvalSuite

SUITES: dict[str, EvalSuite] = {
    placeholder.SUITE.name: placeholder.SUITE,
    courses.SUITE.name: courses.SUITE,
}

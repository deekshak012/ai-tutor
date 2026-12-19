"""The errors a caller can get back from the gateway.

The provider's own exceptions never leave the gateway. Callers only need one question
answered: is this temporary (try again later) or permanent (something is wrong)?
"""


class GatewayError(Exception):
    """Base class for every error the gateway raises."""

    temporary = False

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ModelTimeoutError(GatewayError):
    """No answer within the tier's time limit, even after retrying."""

    temporary = True


class ModelUnavailableError(GatewayError):
    """Rate limited, overloaded, a server error or a network failure, even after retrying."""

    temporary = True


class InvalidRequestError(GatewayError):
    """The request itself is wrong, e.g. the prompt is too long. Retrying won't help."""


class ModelAccessError(GatewayError):
    """Bad API key, no permission, or the model ID doesn't exist. A configuration problem."""

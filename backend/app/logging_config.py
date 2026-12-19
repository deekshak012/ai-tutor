import logging


def configure_logging() -> None:
    """Show the app's own INFO logs, such as the gateway's one line per model call.

    Without this, Python only prints warnings and errors, so INFO lines are dropped.
    """
    app_logger = logging.getLogger("app")
    app_logger.setLevel(logging.INFO)
    if not app_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        app_logger.addHandler(handler)

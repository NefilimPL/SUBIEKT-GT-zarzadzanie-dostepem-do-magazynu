from __future__ import annotations

import logging
import sys
import threading
import traceback
from typing import Callable


class ExceptionCatcher:
    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.on_exception: Callable[[str], None] | None = None

    def install(self) -> None:
        sys.excepthook = self._handle_exception
        threading.excepthook = self._handle_thread_exception

    def capture_current(self) -> None:
        exc_type, exc_value, exc_traceback = sys.exc_info()
        if exc_type is None:
            return
        self._handle_exception(exc_type, exc_value, exc_traceback)

    def _handle_thread_exception(self, args: threading.ExceptHookArgs) -> None:
        self._handle_exception(args.exc_type, args.exc_value, args.exc_traceback)

    def _handle_exception(self, exc_type, exc_value, exc_traceback) -> None:
        details = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
        self.logger.critical("Nieobsluzony wyjatek aplikacji:\n%s", details)
        if self.on_exception:
            self.on_exception(details)

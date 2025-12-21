"""
Centralized trouble collection system.
Collects all issues during node execution for unified output.
"""

import threading
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class Severity(Enum):
    """Issue severity with emoji indicators."""

    DEBUG = ("🔍", 0)
    INFO = ("ℹ️", 1)
    SUCCESS = ("✅", 2)
    WARNING = ("⚠️", 3)
    ERROR = ("❌", 4)

    @property
    def emoji(self) -> str:
        return self.value[0]

    @property
    def level(self) -> int:
        return self.value[1]


@dataclass
class TroubleEntry:
    """Single log entry."""

    severity: Severity
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    context: Optional[str] = None


class TroubleCollector:
    """
    Thread-safe singleton for issue collection.

    Usage:
        trouble = TroubleCollector()
        trouble.clear()  # Start of node execution
        trouble.info("Starting generation...")
        trouble.warning("Using fallback API key")
        trouble.error("Generation failed: timeout")

        # In node output
        return (..., trouble.get_report())
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._entries: List[TroubleEntry] = []
                    cls._instance._min_level = Severity.INFO.level
                    cls._instance._instance_lock = threading.Lock()
        return cls._instance

    def log(
        self,
        severity: Severity,
        message: str,
        context: str = None,
        also_print: bool = True,
    ):
        """Log a trouble entry."""
        if severity.level < self._min_level:
            return

        with self._instance_lock:
            self._entries.append(
                TroubleEntry(severity=severity, message=message, context=context)
            )

        if also_print:
            ctx = f"[{context}] " if context else ""
            print(f"[uz0] {severity.emoji} {ctx}{message}")

    def debug(self, message: str, **kwargs):
        self.log(Severity.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs):
        self.log(Severity.INFO, message, **kwargs)

    def success(self, message: str, **kwargs):
        self.log(Severity.SUCCESS, message, **kwargs)

    def warning(self, message: str, **kwargs):
        self.log(Severity.WARNING, message, **kwargs)

    def error(self, message: str, **kwargs):
        self.log(Severity.ERROR, message, **kwargs)

    def get_report(self) -> str:
        """Get formatted report string."""
        with self._instance_lock:
            if not self._entries:
                return "✅ No issues"

            lines = []
            for entry in self._entries:
                if entry.severity.level >= Severity.INFO.level:
                    ctx = f"[{entry.context}] " if entry.context else ""
                    lines.append(f"{entry.severity.emoji} {ctx}{entry.message}")

            return "\n".join(lines) if lines else "✅ No issues"

    def has_errors(self) -> bool:
        with self._instance_lock:
            return any(e.severity == Severity.ERROR for e in self._entries)

    def clear(self):
        """Clear all entries. Call at start of each node execution."""
        with self._instance_lock:
            self._entries.clear()


# Singleton instance
trouble = TroubleCollector()

from __future__ import annotations


class ArazzoCoreError(Exception):
    """Base class for arazzo-exec core errors."""


class ArazzoParseError(ArazzoCoreError):
    """Raised when a document cannot be parsed into the core AST."""


class ArazzoValidationError(ArazzoCoreError):
    """Raised when validation diagnostics contain blocking errors."""


class ArazzoExecutionError(ArazzoCoreError):
    """Raised when workflow execution fails."""

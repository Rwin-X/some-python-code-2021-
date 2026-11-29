"""User-facing errors raised by the core."""


class MatrixError(Exception):
    """Bad shape, singular matrix, invalid cell, unsupported request."""

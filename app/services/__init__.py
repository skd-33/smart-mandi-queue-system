import math


class ServiceError(Exception):
    """A business-rule violation that can be shown to the user."""


def parse_qty(value, label="Quantity"):
    """Finite number in (0, 100000]. Rejects nan/inf, which float() happily accepts."""
    try:
        q = float(value)
    except (TypeError, ValueError):
        raise ServiceError(f"{label} must be a number.")
    if not math.isfinite(q) or q <= 0 or q > 100000:
        raise ServiceError(f"{label} must be greater than zero and at most 100000.")
    return q

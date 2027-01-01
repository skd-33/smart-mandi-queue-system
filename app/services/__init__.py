import math


class ServiceError(Exception):
    """A business-rule violation that can be shown to the user.

    `msg` is an English template, `params` fill it in; str(e) is the formatted English text, and
    app.i18n.tr_err(e) gives the text in the reader's language."""

    def __init__(self, msg, **params):
        self.msg, self.params = msg, params
        super().__init__(msg.format(**params) if params else msg)


def parse_qty(value, label="Quantity"):
    """Finite number in (0, 100000]. Rejects nan/inf, which float() happily accepts."""
    try:
        q = float(value)
    except (TypeError, ValueError):
        raise ServiceError("{label} must be a number.", label=label)
    if not math.isfinite(q) or q <= 0 or q > 100000:
        raise ServiceError("{label} must be greater than zero and at most 100000.", label=label)
    return q

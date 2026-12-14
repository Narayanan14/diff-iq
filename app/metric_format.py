"""Human-readable percentages without changing the authoritative values."""

from fractions import Fraction


def format_percentage(value: int | Fraction | None) -> str:
    if value is None:
        return "N/A"
    # Fraction rounding is exact, including a tie at a display boundary.
    for places in range(2, 7):
        scale = 10**places
        rounded = round(value * scale)
        if (value == 0 or rounded != 0) and (value >= 100 or rounded != 100 * scale):
            whole, decimal = divmod(abs(rounded), scale)
            sign = "-" if rounded < 0 else ""
            return f"{sign}{whole}.{decimal:0{places}d}%"
    if 0 < value < 1:
        return "<0.000001%"
    if -1 < value < 0:
        return ">-0.000001%"
    return ">99.999999%"

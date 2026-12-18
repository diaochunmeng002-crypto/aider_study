# format probe
def _check_number(value, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(
            f"{name} must be int or float, got {type(value).__name__}"
        )


def add(a, b):
    _check_number(a, "a")
    _check_number(b, "b")
    return a + b


def divide(a, b):
    _check_number(a, "a")
    _check_number(b, "b")
    if b == 0:
        raise ValueError("division by zero")
    return a / b


def sum(a: int, b: int) -> int:
    return a + b

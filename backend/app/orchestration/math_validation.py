"""Independent coefficient checks for a bounded subset of E11 results."""
from fractions import Fraction


def coefficients(node, depth=0):
    if depth > 8 or not isinstance(node, (list, tuple)) or not node:
        raise ValueError("Outside verification subset")
    op, *args = node
    if op == "int" and len(args) == 1 and type(args[0]) is int:
        return {0: Fraction(args[0])}
    if op == "symbol" and args == ["x"]:
        return {1: Fraction(1)}
    if op == "add" and 2 <= len(args) <= 4:
        result = {}
        for arg in args:
            for degree, value in coefficients(arg, depth + 1).items():
                result[degree] = result.get(degree, 0) + value
        return result
    if op == "mul" and 2 <= len(args) <= 4:
        result = {0: Fraction(1)}
        for arg in args:
            part, product = coefficients(arg, depth + 1), {}
            for a, x in result.items():
                for b, y in part.items():
                    if a + b > 8:
                        raise ValueError("Outside verification subset")
                    product[a + b] = product.get(a + b, 0) + x * y
            result = product
        return result
    if op == "pow" and len(args) == 2 and type(args[1]) is int and 0 <= args[1] <= 4:
        if args[1] == 0:
            return {0: Fraction(1)}
        return coefficients(["mul", *([args[0]] * args[1])], depth + 1) if args[1] > 1 else coefficients(args[0], depth + 1)
    raise ValueError("Outside verification subset")


def verify(arguments, data):
    operation = arguments["operation"]
    if operation not in {"differentiate", "integrate", "evaluate"}:
        return False
    try:
        terms = coefficients(arguments["tree"])
    except ValueError:
        return False
    if operation == "differentiate":
        terms = {n - 1: v * n for n, v in terms.items() if n}
    elif operation == "integrate":
        terms = {n + 1: v / (n + 1) for n, v in terms.items()}
    elif operation == "evaluate":
        value = arguments.get("value")
        if type(value) is not int:
            return False
        terms = {0: sum(v * value ** n for n, v in terms.items())}
    import sympy as s
    x = s.Symbol("x")
    expected = sum((s.Rational(v.numerator, v.denominator) * x ** n for n, v in terms.items()), s.Integer(0))
    if data.get("exact") != str(expected):
        raise ValueError("Polynomial result differs from coefficient check")
    return True

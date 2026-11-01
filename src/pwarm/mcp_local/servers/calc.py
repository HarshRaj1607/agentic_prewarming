"""Calculator server: safe arithmetic, summary statistics, unit conversion."""
import ast
import operator
import statistics

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("calc")

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg,
       ast.Mod: operator.mod}
# family and factor to the family's base unit
UNITS = {"m": ("length", 1.0), "km": ("length", 1000.0), "mi": ("length", 1609.344),
         "kg": ("mass", 1.0), "g": ("mass", 0.001), "lb": ("mass", 0.45359237),
         "s": ("time", 1.0), "min": ("time", 60.0), "h": ("time", 3600.0)}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.operand))
    raise ValueError("only numbers and + - * / ** % are allowed")


@mcp.tool()
def evaluate_expression(expression: str) -> float:
    """Evaluate an arithmetic expression such as '(3 + 4) * 2'."""
    return _eval(ast.parse(expression, mode="eval").body)


@mcp.tool()
def statistics_summary(values: list[float]) -> dict:
    """Return count, mean, median, min, max and standard deviation of numbers."""
    sd = statistics.stdev(values) if len(values) > 1 else 0.0
    return {"count": len(values), "mean": statistics.fmean(values),
            "median": statistics.median(values), "min": min(values), "max": max(values),
            "stdev": sd}


@mcp.tool()
def unit_convert(value: float, from_unit: str, to_unit: str) -> float:
    """Convert between units of length (m, km, mi), mass (kg, g, lb) or time (s, min, h)."""
    f_family, f = UNITS[from_unit]
    t_family, t = UNITS[to_unit]
    if f_family != t_family:
        raise ValueError(f"cannot convert {f_family} to {t_family}")
    return value * f / t


if __name__ == "__main__":
    mcp.run()

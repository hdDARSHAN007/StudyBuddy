"""Tools: a safe calculator and Tavily web search."""
import ast
import math
import operator as op
import os

from langchain_core.tools import tool

_BIN = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
        ast.Pow: op.pow, ast.Mod: op.mod, ast.FloorDiv: op.floordiv}
_UNARY = {ast.USub: op.neg, ast.UAdd: op.pos}
_FUNCS = {"sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
          "log": math.log, "log10": math.log10, "exp": math.exp,
          "factorial": math.factorial, "abs": abs, "round": round}
_CONST = {"pi": math.pi, "e": math.e}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Exponent too large")
        return _BIN[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Name) and node.id in _CONST:
        return _CONST[node.id]
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in _FUNCS and not node.keywords):
        return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
    raise ValueError("Unsupported expression")


def safe_calculate(expression: str) -> str:
    """Evaluate arithmetic without eval(); returns result or an error string."""
    try:
        result = _eval(ast.parse(expression.strip().replace("^", "**"), mode="eval").body)
        return str(round(result, 10) if isinstance(result, float) else result)
    except ZeroDivisionError:
        return "Error: division by zero."
    except Exception as exc:  # noqa: BLE001
        return f"Error: could not calculate '{expression}' ({exc})."


@tool
def calculator(expression: str) -> str:
    """Evaluate a math expression, e.g. '(12+8)*3/4', 'sqrt(144)', '2^10'.
    Supports + - * / ** % //, parentheses, sqrt, sin, cos, tan, log, log10, exp,
    factorial, abs, round, pi, e. Use for ANY arithmetic."""
    return safe_calculate(expression)


def get_tools() -> list:
    """Return available tools. Search is skipped gracefully without a Tavily key."""
    tools = [calculator]
    if os.getenv("TAVILY_API_KEY"):
        try:
            from langchain_tavily import TavilySearch
            tools.append(TavilySearch(max_results=3, name="tavily_search",
                description="Search the web for current events or facts needing "
                            "verification. Do NOT use for stable textbook knowledge."))
        except Exception:  # noqa: BLE001
            pass
    return tools
import ast
from dataclasses import dataclass, field
from enum import Enum
import re
import time
from typing import Any, Dict, List, Optional, Tuple
import sympy
from sympy import Matrix, Rational, Symbol, diff, expand, factor, integrate, limit, simplify, solve, sympify
from sympy import cos, exp, log, pi, sin, sqrt, tan


class MathRoute(str, Enum):
    CONCEPTUAL_EXPLANATION = "CONCEPTUAL_EXPLANATION"
    EXACT_ARITHMETIC = "EXACT_ARITHMETIC"
    ALGEBRAIC_SIMPLIFICATION = "ALGEBRAIC_SIMPLIFICATION"
    EQUATION_SOLVING = "EQUATION_SOLVING"
    TRIGONOMETRIC_VERIFICATION = "TRIGONOMETRIC_VERIFICATION"
    DIFFERENTIATION = "DIFFERENTIATION"
    INTEGRATION = "INTEGRATION"
    LIMIT_EVALUATION = "LIMIT_EVALUATION"
    MATRIX_OPERATION = "MATRIX_OPERATION"
    SCIENTIFIC_FORMULA_SUBSTITUTION = "SCIENTIFIC_FORMULA_SUBSTITUTION"
    UNIT_CONVERSION = "UNIT_CONVERSION"
    ANSWER_EQUIVALENCE = "ANSWER_EQUIVALENCE"
    AMBIGUOUS_QUESTION = "AMBIGUOUS_QUESTION"
    UNSUPPORTED_QUESTION = "UNSUPPORTED_QUESTION"


class VerificationState(str, Enum):
    SYMBOLICALLY_VERIFIED = "SYMBOLICALLY_VERIFIED"
    NUMERICALLY_VERIFIED = "NUMERICALLY_VERIFIED"
    CONDITIONALLY_VERIFIED = "CONDITIONALLY_VERIFIED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    VERIFICATION_UNAVAILABLE = "VERIFICATION_UNAVAILABLE"


MAX_EXPR_LEN = 200
MAX_AST_NODES = 45
MAX_AST_DEPTH = 8
MAX_NUMERIC_MAG = 1e9
MAX_EXPONENT = 12
MAX_VARS = 4
MAX_MATRIX_DIM = 4

_ALLOWED_FUNCS = {"sin": sin, "cos": cos, "tan": tan, "sqrt": sqrt, "log": log, "exp": exp}
_ALLOWED_CONSTS = {"pi": pi}
_ALLOWED_NODES = (
    ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Name, ast.Call, ast.Load,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.USub, ast.UAdd,
)

UNIT_TABLE: Dict[str, Tuple[str, float]] = {
    "m": ("length", 1.0), "cm": ("length", 0.01), "km": ("length", 1000.0),
    "s": ("time", 1.0), "min": ("time", 60.0), "h": ("time", 3600.0),
    "kg": ("mass", 1.0), "g": ("mass", 0.001),
    "m/s": ("speed", 1.0), "km/h": ("speed", 1.0 / 3.6),
    "m/s^2": ("acceleration", 1.0),
    "N": ("force", 1.0), "J": ("energy", 1.0), "kJ": ("energy", 1000.0),
    "V": ("voltage", 1.0), "A": ("current", 1.0), "ohm": ("resistance", 1.0),
    "mol": ("amount", 1.0), "L": ("volume", 1.0), "mL": ("volume", 0.001), "M": ("molarity", 1.0),
}

FORMULA_REGISTRY: Dict[str, Dict[str, Any]] = {
    "PHY_NEWTON_2": {
        "formula_id": "PHY_NEWTON_2", "subject": "Physics", "chapter": "Laws of Motion",
        "expression": "m * a", "variables": {"m": "kg", "a": "m/s^2"}, "result_unit": "N",
        "conditions": ["constant mass", "inertial frame"], "verification_status": "PENDING_HUMAN_REVIEW",
    },
    "PHY_KIN_V": {
        "formula_id": "PHY_KIN_V", "subject": "Physics", "chapter": "Motion in a Straight Line",
        "expression": "u + a * t", "variables": {"u": "m/s", "a": "m/s^2", "t": "s"}, "result_unit": "m/s",
        "conditions": ["uniform acceleration"], "verification_status": "PENDING_HUMAN_REVIEW",
    },
    "PHY_KE": {
        "formula_id": "PHY_KE", "subject": "Physics", "chapter": "Work, Energy and Power",
        "expression": "0.5 * m * v**2", "variables": {"m": "kg", "v": "m/s"}, "result_unit": "J",
        "conditions": ["non-relativistic speed"], "verification_status": "PENDING_HUMAN_REVIEW",
    },
    "PHY_OHM": {
        "formula_id": "PHY_OHM", "subject": "Physics", "chapter": "Current Electricity",
        "expression": "I * R", "variables": {"I": "A", "R": "ohm"}, "result_unit": "V",
        "conditions": ["ohmic conductor", "constant temperature"], "verification_status": "PENDING_HUMAN_REVIEW",
    },
    "CHEM_MOLARITY": {
        "formula_id": "CHEM_MOLARITY", "subject": "Chemistry", "chapter": "Solutions",
        "expression": "n / V", "variables": {"n": "mol", "V": "L"}, "result_unit": "M",
        "conditions": ["V > 0"], "verification_status": "PENDING_HUMAN_REVIEW",
    },
}


@dataclass
class MathRequest:
    operation: MathRoute
    expression: str = ""
    variables: Dict[str, Any] = field(default_factory=dict)
    target_variable: str = "x"
    limit_point: Optional[str] = None
    supplied_answer: Optional[str] = None
    formula_id: Optional[str] = None
    from_unit: Optional[str] = None
    to_unit: Optional[str] = None
    value: Optional[float] = None
    matrix_a: Optional[List[List[float]]] = None
    matrix_b: Optional[List[List[float]]] = None
    matrix_op: Optional[str] = None


@dataclass
class MathResult:
    route: MathRoute
    verification_state: VerificationState
    exact_result: Optional[str] = None
    numeric_result: Optional[float] = None
    units: Optional[str] = None
    assumptions: List[str] = field(default_factory=list)
    steps: List[str] = field(default_factory=list)
    error: Optional[str] = None
    latency_ms: float = 0.0
    formula_id: Optional[str] = None
    formula_verification_status: Optional[str] = None


def _ast_depth(node: ast.AST) -> int:
    children = list(ast.iter_child_nodes(node))
    return 1 if not children else 1 + max(_ast_depth(c) for c in children)


def validate_and_parse_expr(expr: str) -> Tuple[Optional[sympy.Expr], Optional[str]]:
    if not expr or len(expr) > MAX_EXPR_LEN:
        return None, "INVALID_LENGTH"
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return None, "SYNTAX_ERROR"
    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_AST_NODES:
        return None, "AST_NODE_LIMIT_EXCEEDED"
    if _ast_depth(tree) > MAX_AST_DEPTH:
        return None, "AST_DEPTH_LIMIT_EXCEEDED"

    var_names = set()
    for node in nodes:
        if not isinstance(node, _ALLOWED_NODES):
            return None, f"DISALLOWED_NODE:{type(node).__name__}"
        if isinstance(node, ast.Constant):
            if not isinstance(node.value, (int, float)) or isinstance(node.value, bool):
                return None, "NON_NUMERIC_CONSTANT"
            if abs(node.value) > MAX_NUMERIC_MAG:
                return None, "NUMERIC_MAGNITUDE_LIMIT_EXCEEDED"
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCS:
                return None, "DISALLOWED_FUNCTION"
            if node.keywords or len(node.args) != 1:
                return None, "INVALID_FUNCTION_ARITY"
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            if isinstance(node.right, ast.BinOp) and isinstance(node.right.op, ast.Pow):
                return None, "NESTED_EXPONENT_BLOCKED"
            if isinstance(node.right, ast.Constant) and isinstance(node.right.value, (int, float)):
                if abs(node.right.value) > MAX_EXPONENT:
                    return None, "EXPONENT_LIMIT_EXCEEDED"
            elif not isinstance(node.right, ast.Constant):
                return None, "NON_CONSTANT_EXPONENT_BLOCKED"
        if isinstance(node, ast.Name):
            if node.id not in _ALLOWED_FUNCS and node.id not in _ALLOWED_CONSTS:
                var_names.add(node.id)
    if len(var_names) > MAX_VARS:
        return None, "VARIABLE_LIMIT_EXCEEDED"

    local_dict: Dict[str, Any] = {**_ALLOWED_FUNCS, **_ALLOWED_CONSTS}
    for v in var_names:
        local_dict[v] = Symbol(v)
    try:
        parsed = sympify(expr, locals=local_dict, evaluate=True)
        return parsed, None
    except Exception as exc:
        return None, f"SYMPY_PARSE_ERROR:{type(exc).__name__}"


def convert_unit(value: float, from_unit: str, to_unit: str) -> MathResult:
    t0 = time.perf_counter()
    if from_unit not in UNIT_TABLE or to_unit not in UNIT_TABLE:
        return MathResult(MathRoute.UNIT_CONVERSION, VerificationState.VERIFICATION_UNAVAILABLE, error="UNSUPPORTED_UNIT")
    d1, f1 = UNIT_TABLE[from_unit]
    d2, f2 = UNIT_TABLE[to_unit]
    if d1 != d2:
        return MathResult(MathRoute.UNIT_CONVERSION, VerificationState.VERIFICATION_FAILED, error=f"DIMENSION_MISMATCH:{d1}!={d2}")
    result = float(value) * f1 / f2
    return MathResult(
        route=MathRoute.UNIT_CONVERSION,
        verification_state=VerificationState.SYMBOLICALLY_VERIFIED,
        exact_result=f"{result:.6g}",
        numeric_result=result,
        units=to_unit,
        steps=[f"Convert {value} {from_unit} to base SI ({value * f1} {d1}), then to {to_unit}."],
        latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
    )


def route_natural_question(text: str) -> MathRoute:
    q = (text or "").strip().lower()
    if not q:
        return MathRoute.AMBIGUOUS_QUESTION
    if any(k in q for k in ("derivative", "differentiate", "d/dx")):
        return MathRoute.DIFFERENTIATION
    if any(k in q for k in ("integrate", "integral", "antiderivative")):
        return MathRoute.INTEGRATION
    if "limit" in q:
        return MathRoute.LIMIT_EVALUATION
    if any(k in q for k in ("matrix", "determinant", "transpose")):
        return MathRoute.MATRIX_OPERATION
    if any(k in q for k in ("convert", "unit")):
        return MathRoute.UNIT_CONVERSION
    if any(k in q for k in ("solve", "roots of", "find x")):
        return MathRoute.EQUATION_SOLVING
    if any(k in q for k in ("simplify", "expand", "factor")):
        return MathRoute.ALGEBRAIC_SIMPLIFICATION
    if any(k in q for k in ("sin(", "cos(", "tan(", "identity")):
        return MathRoute.TRIGONOMETRIC_VERIFICATION
    if re.fullmatch(r"[\d\s+\-*/().^]+", q):
        return MathRoute.EXACT_ARITHMETIC
    return MathRoute.CONCEPTUAL_EXPLANATION


def solve_math_request(req: MathRequest) -> MathResult:
    t0 = time.perf_counter()
    op = req.operation

    if op in (MathRoute.AMBIGUOUS_QUESTION, MathRoute.UNSUPPORTED_QUESTION, MathRoute.CONCEPTUAL_EXPLANATION):
        return MathResult(
            op,
            VerificationState.VERIFICATION_UNAVAILABLE,
            error=op.value,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        )

    if op == MathRoute.UNIT_CONVERSION:
        if req.value is None or not req.from_unit or not req.to_unit:
            return MathResult(op, VerificationState.VERIFICATION_UNAVAILABLE, error="MISSING_UNIT_INPUTS")
        return convert_unit(req.value, req.from_unit, req.to_unit)

    if op == MathRoute.MATRIX_OPERATION:
        if not req.matrix_a or len(req.matrix_a) > MAX_MATRIX_DIM or any(len(r) > MAX_MATRIX_DIM for r in req.matrix_a):
            return MathResult(op, VerificationState.VERIFICATION_UNAVAILABLE, error="MATRIX_DIM_LIMIT_EXCEEDED")
        try:
            A = Matrix(req.matrix_a)
            if req.matrix_op == "det":
                if A.rows != A.cols:
                    return MathResult(op, VerificationState.VERIFICATION_FAILED, error="NON_SQUARE_MATRIX")
                val = A.det()
                return MathResult(op, VerificationState.SYMBOLICALLY_VERIFIED, exact_result=str(val), steps=[f"Compute det of {A.rows}x{A.cols} matrix"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))
            if req.matrix_op == "transpose":
                return MathResult(op, VerificationState.SYMBOLICALLY_VERIFIED, exact_result=str(A.T.tolist()), steps=["Transpose rows and columns"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))
            if req.matrix_op in ("add", "mul"):
                if not req.matrix_b or len(req.matrix_b) > MAX_MATRIX_DIM or any(len(r) > MAX_MATRIX_DIM for r in req.matrix_b):
                    return MathResult(op, VerificationState.VERIFICATION_UNAVAILABLE, error="INVALID_MATRIX_B")
                B = Matrix(req.matrix_b)
                R = (A + B) if req.matrix_op == "add" else (A * B)
                return MathResult(op, VerificationState.SYMBOLICALLY_VERIFIED, exact_result=str(R.tolist()), steps=[f"Matrix {req.matrix_op}"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))
            return MathResult(op, VerificationState.VERIFICATION_UNAVAILABLE, error="UNSUPPORTED_MATRIX_OP")
        except Exception as exc:
            return MathResult(op, VerificationState.VERIFICATION_FAILED, error=f"MATRIX_ERROR:{type(exc).__name__}")

    if op == MathRoute.SCIENTIFIC_FORMULA_SUBSTITUTION:
        spec = FORMULA_REGISTRY.get(req.formula_id or "")
        if not spec:
            return MathResult(op, VerificationState.VERIFICATION_UNAVAILABLE, error="UNKNOWN_FORMULA_ID")
        missing = [k for k in spec["variables"] if k not in req.variables]
        if missing:
            return MathResult(op, VerificationState.VERIFICATION_UNAVAILABLE, error=f"MISSING_VARIABLES:{','.join(missing)}")
        parsed, err = validate_and_parse_expr(spec["expression"])
        if err or parsed is None:
            return MathResult(op, VerificationState.VERIFICATION_FAILED, error=err)
        subs_map = {Symbol(k): sympify(req.variables[k]) for k in spec["variables"]}
        if spec["formula_id"] == "CHEM_MOLARITY" and float(req.variables["V"]) <= 0:
            return MathResult(op, VerificationState.VERIFICATION_FAILED, error="DOMAIN_VIOLATION:V<=0")
        val = simplify(parsed.subs(subs_map))
        return MathResult(
            op,
            VerificationState.CONDITIONALLY_VERIFIED,
            exact_result=str(val),
            numeric_result=float(val.evalf()) if val.is_number else None,
            units=spec["result_unit"],
            assumptions=list(spec["conditions"]),
            steps=[f"Formula {spec['formula_id']}: {spec['expression']}", f"Substitute {req.variables}", f"Result = {val} {spec['result_unit']}"],
            formula_id=spec["formula_id"],
            formula_verification_status=spec["verification_status"],
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        )

    expr, err = validate_and_parse_expr(req.expression)
    if err or expr is None:
        return MathResult(op, VerificationState.VERIFICATION_FAILED, error=err)

    x = Symbol(req.target_variable)
    try:
        if op == MathRoute.EXACT_ARITHMETIC:
            if expr.has(sympy.zoo, sympy.nan):
                return MathResult(op, VerificationState.VERIFICATION_FAILED, error="UNDEFINED_EXPRESSION")
            res = simplify(expr)
            return MathResult(op, VerificationState.SYMBOLICALLY_VERIFIED, exact_result=str(res), numeric_result=float(res.evalf()) if res.is_number else None, steps=[f"Evaluate {req.expression} = {res}"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))

        if op == MathRoute.ALGEBRAIC_SIMPLIFICATION:
            res = simplify(expr)
            return MathResult(op, VerificationState.SYMBOLICALLY_VERIFIED, exact_result=str(res), steps=[f"Simplify {req.expression} -> {res}"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))

        if op == MathRoute.EQUATION_SOLVING:
            sols = solve(expr, x)
            verified = [s for s in sols if simplify(expr.subs(x, s)) == 0]
            state = VerificationState.SYMBOLICALLY_VERIFIED if len(verified) == len(sols) and sols else VerificationState.VERIFICATION_FAILED
            return MathResult(op, state, exact_result=str([str(s) for s in verified]), steps=[f"Solve {req.expression} = 0 for {req.target_variable}", f"Verified by substitution: {verified}"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))

        if op == MathRoute.TRIGONOMETRIC_VERIFICATION:
            diff_expr = simplify(expr)
            ok = diff_expr == 0
            return MathResult(op, VerificationState.SYMBOLICALLY_VERIFIED if ok else VerificationState.VERIFICATION_FAILED, exact_result=str(diff_expr), steps=[f"Simplify identity difference -> {diff_expr}"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))

        if op == MathRoute.DIFFERENTIATION:
            d = diff(expr, x)
            return MathResult(op, VerificationState.SYMBOLICALLY_VERIFIED, exact_result=str(d), steps=[f"d/d{req.target_variable} ({req.expression}) = {d}"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))

        if op == MathRoute.INTEGRATION:
            antid = integrate(expr, x)
            check = simplify(diff(antid, x) - expr)
            state = VerificationState.SYMBOLICALLY_VERIFIED if check == 0 else VerificationState.VERIFICATION_UNAVAILABLE
            return MathResult(op, state, exact_result=f"{antid} + C", steps=[f"Integrate ({req.expression}) d{req.target_variable}", f"Verify d/d{req.target_variable}({antid}) - ({req.expression}) = {check}"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))

        if op == MathRoute.LIMIT_EVALUATION:
            if req.limit_point is None:
                return MathResult(op, VerificationState.VERIFICATION_UNAVAILABLE, error="MISSING_LIMIT_POINT")
            pt, pt_err = validate_and_parse_expr(req.limit_point)
            if pt_err or pt is None:
                return MathResult(op, VerificationState.VERIFICATION_FAILED, error=pt_err)
            val = limit(expr, x, pt)
            return MathResult(op, VerificationState.SYMBOLICALLY_VERIFIED, exact_result=str(val), steps=[f"lim_{{{req.target_variable}->{req.limit_point}}} ({req.expression}) = {val}"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))

        if op == MathRoute.ANSWER_EQUIVALENCE:
            if not req.supplied_answer:
                return MathResult(op, VerificationState.VERIFICATION_UNAVAILABLE, error="MISSING_SUPPLIED_ANSWER")
            sup, s_err = validate_and_parse_expr(req.supplied_answer)
            if s_err or sup is None:
                return MathResult(op, VerificationState.VERIFICATION_FAILED, error=s_err)
            eq = simplify(expr - sup) == 0
            return MathResult(op, VerificationState.SYMBOLICALLY_VERIFIED if eq else VerificationState.VERIFICATION_FAILED, exact_result=str(eq), steps=[f"Check simplify(({req.expression}) - ({req.supplied_answer})) == 0 -> {eq}"], latency_ms=round((time.perf_counter() - t0) * 1000.0, 3))

        return MathResult(op, VerificationState.VERIFICATION_UNAVAILABLE, error="UNSUPPORTED_OPERATION")
    except Exception as exc:
        return MathResult(op, VerificationState.VERIFICATION_FAILED, error=f"COMPUTATION_ERROR:{type(exc).__name__}")

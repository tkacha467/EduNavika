from dataclasses import asdict
import multiprocessing as mp
from typing import Any, Dict
from backend.app.services.neuro_symbolic_math import (
    MathRequest,
    MathResult,
    MathRoute,
    VerificationState,
    solve_math_request,
)


def _worker_entry(payload: Dict[str, Any], out_q: mp.Queue) -> None:
    try:
        req = MathRequest(
            operation=MathRoute(payload["operation"]),
            expression=payload.get("expression", ""),
            variables=payload.get("variables") or {},
            target_variable=payload.get("target_variable", "x"),
            limit_point=payload.get("limit_point"),
            supplied_answer=payload.get("supplied_answer"),
            formula_id=payload.get("formula_id"),
            from_unit=payload.get("from_unit"),
            to_unit=payload.get("to_unit"),
            value=payload.get("value"),
            matrix_a=payload.get("matrix_a"),
            matrix_b=payload.get("matrix_b"),
            matrix_op=payload.get("matrix_op"),
        )
        res = solve_math_request(req)
        data = asdict(res)
        data["route"] = res.route.value
        data["verification_state"] = res.verification_state.value
        out_q.put({"ok": True, "result": data})
    except Exception as exc:
        out_q.put({"ok": False, "error": f"WORKER_ERROR:{type(exc).__name__}"})


def run_math_isolated(req: MathRequest, timeout_s: float = 5.0) -> MathResult:
    ctx = mp.get_context("spawn")
    out_q = ctx.Queue(maxsize=1)
    payload = asdict(req)
    payload["operation"] = req.operation.value
    proc = ctx.Process(target=_worker_entry, args=(payload, out_q), daemon=True)
    proc.start()
    proc.join(timeout=timeout_s)
    if proc.is_alive():
        proc.terminate()
        proc.join(timeout=1.0)
        if proc.is_alive():
            proc.kill()
            proc.join(timeout=1.0)
        return MathResult(
            route=req.operation,
            verification_state=VerificationState.VERIFICATION_UNAVAILABLE,
            error=f"COMPUTATION_TIMEOUT:{timeout_s}s",
        )
    if out_q.empty():
        return MathResult(
            route=req.operation,
            verification_state=VerificationState.VERIFICATION_FAILED,
            error="WORKER_NO_OUTPUT",
        )
    msg = out_q.get()
    if not msg.get("ok"):
        return MathResult(
            route=req.operation,
            verification_state=VerificationState.VERIFICATION_FAILED,
            error=msg.get("error", "WORKER_FAILED"),
        )
    d = msg["result"]
    return MathResult(
        route=MathRoute(d["route"]),
        verification_state=VerificationState(d["verification_state"]),
        exact_result=d.get("exact_result"),
        numeric_result=d.get("numeric_result"),
        units=d.get("units"),
        assumptions=d.get("assumptions") or [],
        steps=d.get("steps") or [],
        error=d.get("error"),
        latency_ms=float(d.get("latency_ms") or 0.0),
        formula_id=d.get("formula_id"),
        formula_verification_status=d.get("formula_verification_status"),
    )

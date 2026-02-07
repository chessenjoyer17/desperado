from desperado.base import Specification

from .ir import And, Cmp, Const, Expr, Not, Or, Param


def bind_params(expr: Expr, spec: Specification) -> Expr:
    if isinstance(expr, Param):
        return Const(getattr(spec, expr.name))

    if isinstance(expr, Cmp):
        return Cmp(
            expr.op,
            bind_params(expr.left, spec),
            bind_params(expr.right, spec),
        )

    if isinstance(expr, And):
        return And(tuple(bind_params(x, spec) for x in expr.items))

    if isinstance(expr, Or):
        return Or(tuple(bind_params(x, spec) for x in expr.items))

    if isinstance(expr, Not):
        return Not(bind_params(expr.item, spec))

    return expr

import ast
import inspect
import textwrap

from desperado.base import Specification

from .errors import SpecAstError
from .ir import And, Cmp, Const, Expr, Field, Not, Or, Param

_OP = {
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.In: "in",
    ast.NotIn: "not in",
}


def build_ir_from_spec_class(spec_cls: type[Specification]) -> Expr:
    cand_name, ret_expr = _extract_return_expr_ast(spec_cls)
    return _AstToIR(cand_name).visit(ret_expr)


def _extract_return_expr_ast(spec_cls: type[Specification]) -> tuple[str, ast.AST]:
    fn = spec_cls.is_satisfied_by
    try:
        src = inspect.getsource(fn)
    except OSError as e:
        raise SpecAstError("No source for is_satisfied_by.") from e

    src = textwrap.dedent(src)
    mod = ast.parse(src)

    func = next((n for n in mod.body if isinstance(n, ast.FunctionDef)), None)
    if not func:
        raise SpecAstError("No FunctionDef in source of is_satisfied_by")

    if len(func.args.args) < 2:
        raise SpecAstError("Awaiting signature (self, candidate)")

    cand_name = func.args.args[1].arg

    ret = next(
        (n for n in func.body if isinstance(n, ast.Return) and n.value is not None),
        None,
    )
    if not ret:
        raise SpecAstError("is_satisfied_by should have return <expr>")

    _validate_return_expr(ret.value)
    return cand_name, ret.value


def _validate_return_expr(expr: ast.AST) -> None:
    allowed = (
        ast.Compare,
        ast.BoolOp,
        ast.UnaryOp,
        ast.Name,
        ast.Attribute,
        ast.Constant,
        ast.Tuple,
        ast.List,
        ast.Load,
        ast.And,
        ast.Or,
        ast.Not,
        ast.Eq,
        ast.NotEq,
        ast.Gt,
        ast.GtE,
        ast.Lt,
        ast.LtE,
        ast.In,
        ast.NotIn,
    )
    forbidden = (
        ast.Call,
        ast.Subscript,
        ast.Lambda,
        ast.BinOp,
        ast.IfExp,
        ast.Dict,
        ast.Set,
    )

    for n in ast.walk(expr):
        if isinstance(n, forbidden):
            raise SpecAstError(f"Forbidden in return expr: {type(n).__name__}")
        if not isinstance(n, allowed):
            raise SpecAstError(f"Unsupported return: {type(n).__name__}")


class _AstToIR(ast.NodeVisitor):
    def __init__(self, cand_name: str):
        self.cand_name = cand_name

    def visit_BoolOp(self, node: ast.BoolOp) -> Expr:
        items = tuple(self.visit(v) for v in node.values)
        if isinstance(node.op, ast.And):
            return And(items)
        if isinstance(node.op, ast.Or):
            return Or(items)
        raise SpecAstError("Supported only and/or")

    def visit_UnaryOp(self, node: ast.UnaryOp) -> Expr:
        if isinstance(node.op, ast.Not):
            return Not(self.visit(node.operand))
        raise SpecAstError("Supported only not")

    def visit_Compare(self, node: ast.Compare) -> Expr:
        if len(node.ops) != 1 or len(node.comparators) != 1:
            raise SpecAstError("Only simple comparisons (without chains) are supported")

        op_t = type(node.ops[0])
        if op_t not in _OP:
            raise SpecAstError(f"Unsopported: {op_t.__name__}")

        left = self.visit(node.left)
        right = self.visit(node.comparators[0])
        return Cmp(_OP[op_t], left, right)

    def visit_Attribute(self, node: ast.Attribute) -> Expr:
        if isinstance(node.value, ast.Name) and node.value.id == self.cand_name:
            return Field(node.attr)

        if isinstance(node.value, ast.Name) and node.value.id == "self":
            return Param(node.attr)

        raise SpecAstError("Allowed only candidate.<field> and self.<param>")

    def visit_Constant(self, node: ast.Constant) -> Expr:
        return Const(node.value)

    def visit_Tuple(self, node: ast.Tuple) -> Expr:
        vals = []
        for el in node.elts:
            if not isinstance(el, ast.Constant):
                raise SpecAstError("In tuple allowed only consts")
            vals.append(el.value)
        return Const(tuple(vals))

    def visit_List(self, node: ast.List) -> Expr:
        vals = []
        for el in node.elts:
            if not isinstance(el, ast.Constant):
                raise SpecAstError("In list allowed only consts")
            vals.append(el.value)
        return Const(vals)

    def visit_Name(self, node: ast.Name) -> Expr:
        raise SpecAstError("Awaiting candidate.<field> or self.<param>")

    def generic_visit(self, node: ast.AST) -> Expr:
        raise SpecAstError(f"Does not support: {type(node).__name__}")

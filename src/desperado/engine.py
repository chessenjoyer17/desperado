from desperado.base import Specification

from .bind import bind_params
from .extract import build_ir_from_spec_class
from .ir import Expr


class IREngine:
    def __init__(self) -> None:
        self._ir_cache: dict[type, Expr] = {}

    def get_ir(self, spec_cls: type[Specification]) -> Expr:
        ir = self._ir_cache.get(spec_cls)
        if ir is None:
            ir = build_ir_from_spec_class(spec_cls)
            self._ir_cache[spec_cls] = ir
        return ir

    def bind(self, ir: Expr, spec_obj: Specification) -> Expr:
        return bind_params(ir, spec_obj)

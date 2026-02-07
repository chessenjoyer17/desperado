from dataclasses import dataclass, field, is_dataclass
from dataclasses import fields as dc_fields
from inspect import signature
from typing import Any, Callable, Mapping, Sequence

from sqlalchemy import Table, and_, false, or_, select, true
from sqlalchemy.sql import Executable
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import FromClause

from desperado.base import Specification
from desperado.engine import IREngine
from desperado.ir import And as IRAnd
from desperado.ir import Cmp as IRCmp
from desperado.ir import Const as IRConst
from desperado.ir import Expr
from desperado.ir import Field as IRField
from desperado.ir import Not as IRNot
from desperado.ir import Or as IROr


class SACoreCompileError(ValueError):
    pass


@dataclass(frozen=True)
class SACoreConfig:
    from_: FromClause
    field_map: Mapping[str, ColumnElement[Any]]
    select: tuple[ColumnElement[Any], ...] = ()
    order_by: tuple[ColumnElement[Any], ...] = ()
    default_where: ColumnElement[bool] | None = None
    value_adapters: Mapping[str, Callable[[Any], Any]] = field(default_factory=dict)

    @classmethod
    def for_entity(
        cls,
        *,
        entity_type: type,
        table: Table,
        alias: str | None = None,
        rename: Mapping[str, str] | None = None,
        extra_fields: Mapping[str, ColumnElement[Any]] | None = None,
        select_fields: Sequence[str] | None = None,
        order_by: Sequence[str] | None = None,
        default_where: ColumnElement[bool] | None = None,
        value_adapters: Mapping[str, Callable[[Any], Any]] | None = None,
    ) -> "SACoreConfig":
        rename = rename or {}
        extra_fields = extra_fields or {}
        value_adapters = value_adapters or {}

        from_: FromClause = table.alias(alias) if alias else table

        entity_names = _entity_field_names(entity_type)

        fmap: dict[str, ColumnElement[Any]] = {}
        for name in entity_names:
            if name in extra_fields:
                fmap[name] = extra_fields[name]
                continue

            col_name = rename.get(name, name)
            if not hasattr(from_.c, col_name):
                raise SACoreCompileError(
                    f"Column '{col_name}' for field '{name}' is not present in `from_`. "
                    f"Available columns: {list(from_.c.keys())}"
                )
            fmap[name] = from_.c[col_name]

        for name, col in extra_fields.items():
            fmap.setdefault(name, col)

        if select_fields is None:
            sel = tuple(fmap[n] for n in entity_names if n in fmap)
        else:
            sel = tuple(fmap[n] for n in select_fields)

        if order_by is None:
            ob = ()
        else:
            ob = tuple(fmap[n] for n in order_by)

        return cls(
            from_=from_,
            field_map=fmap,
            select=sel,
            order_by=ob,
            default_where=default_where,
            value_adapters=value_adapters,
        )


@dataclass
class SACoreCompiler:
    engine: IREngine
    spec_config: dict[type[Specification], SACoreConfig]

    def compile(self, spec: Specification) -> Executable:
        spec_type = type(spec)
        conf = self._get_conf(spec_type)

        predicate = self._compile_predicate(spec)

        stmt = select(*self._select_cols(conf)).select_from(conf.from_).where(predicate)

        if conf.order_by:
            stmt = stmt.order_by(*conf.order_by)

        return stmt

    def _compile_predicate(self, spec: Specification) -> ColumnElement[bool]:
        spec_type = type(spec)
        conf = self._get_conf(spec_type)

        ir = self.engine.get_ir(spec_type)
        expr: Expr = self.engine.bind(ir, spec)

        predicate = self._compile_expr(expr, conf)

        if conf.default_where is not None:
            predicate = and_(conf.default_where, predicate)

        return predicate

    def _get_conf(self, spec_type: type[Specification]) -> SACoreConfig:
        try:
            return self.spec_config[spec_type]
        except KeyError as e:
            raise SACoreCompileError(
                f"No SACoreConfig registered for spec {spec_type.__name__}"
            ) from e

    def _select_cols(self, conf: SACoreConfig) -> tuple[ColumnElement[Any], ...]:
        if conf.select:
            return conf.select
        keys = sorted(conf.field_map.keys())
        return tuple(conf.field_map[k] for k in keys)

    def _compile_expr(self, expr: Expr, conf: SACoreConfig) -> ColumnElement[bool]:
        if isinstance(expr, IRAnd):
            parts = [self._compile_expr(x, conf) for x in expr.items]
            return and_(*parts)

        if isinstance(expr, IROr):
            parts = [self._compile_expr(x, conf) for x in expr.items]
            return or_(*parts)

        if isinstance(expr, IRNot):
            return ~self._compile_expr(expr.item, conf)

        if isinstance(expr, IRCmp):
            return self._compile_cmp(expr, conf)

        raise SACoreCompileError(f"Unsupported expression node: {type(expr).__name__}")

    def _compile_cmp(self, node: IRCmp, conf: SACoreConfig) -> ColumnElement[bool]:
        if not isinstance(node.left, IRField):
            raise SACoreCompileError(
                "Left side of a comparison must be candidate.<field>"
            )

        if not isinstance(node.right, IRConst):
            raise SACoreCompileError(
                "Right side of a comparison must be a constant (after binding self.*)"
            )

        field_name = node.left.name
        col = self._resolve_field(field_name, conf)
        val = self._adapt_value(field_name, node.right.value, conf)

        op = node.op

        if op == "==":
            return col == val
        if op == "!=":
            return col != val
        if op == ">":
            return col > val
        if op == ">=":
            return col >= val
        if op == "<":
            return col < val
        if op == "<=":
            return col <= val

        if op in ("in", "not in"):
            values = self._as_values(val)
            if len(values) == 0:
                return false() if op == "in" else true()
            clause = col.in_(values)
            return clause if op == "in" else ~clause

        raise SACoreCompileError(f"Unsupported comparison operator: {op}")

    def _resolve_field(self, field_name: str, conf: SACoreConfig) -> ColumnElement[Any]:
        try:
            return conf.field_map[field_name]
        except KeyError as e:
            raise SACoreCompileError(
                f"Field '{field_name}' is not mapped. Available: {sorted(conf.field_map.keys())}"
            ) from e

    def _adapt_value(self, field_name: str, value: Any, conf: SACoreConfig) -> Any:
        adapter = conf.value_adapters.get(field_name)
        if adapter is None:
            return value
        if isinstance(value, (list, tuple, set, frozenset)):
            return [adapter(v) for v in value]
        return adapter(value)

    def _as_values(self, value: Any) -> list[Any]:
        if isinstance(value, (list, tuple, set, frozenset)):
            return list(value)
        raise SACoreCompileError(
            "IN expects an iterable (tuple/list/set) on the right side"
        )


def _entity_field_names(
    entity_type: type,
    entity_fields: Sequence[str] | None = None,
    use_init_fields: bool | None = None,
) -> list[str]:
    if entity_fields is not None:
        return list(entity_fields)
    if is_dataclass(entity_type):
        return [f.name for f in dc_fields(entity_type)]
    if use_init_fields:
        return list(signature(entity_type.__init__).parameters.keys())

    raise TypeError(
        f"Cannot infer fields for entity type {entity_type!r}. "
        f"Provide entity_fields or enable use_init_fields."
    )

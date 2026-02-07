from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Expr:
    pass


@dataclass(frozen=True)
class Field(Expr):
    name: str  # candidate.<name>


@dataclass(frozen=True)
class Param(Expr):
    name: str  # self.<name>


@dataclass(frozen=True)
class Const(Expr):
    value: Any


@dataclass(frozen=True)
class Cmp(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass(frozen=True)
class And(Expr):
    items: tuple[Expr, ...]


@dataclass(frozen=True)
class Or(Expr):
    items: tuple[Expr, ...]


@dataclass(frozen=True)
class Not(Expr):
    item: Expr

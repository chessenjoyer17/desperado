from dataclasses import asdict

from sqlalchemy import (
    Boolean,
    Column,
    Connection,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
)

from demo.domain import User, UserRepo
from desperado.backends.sqlalchemy.core import SACoreCompiler
from desperado.base import Specification

metadata = MetaData()

users_table = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("age", Integer),
    Column("country", String),
    Column("is_active", Boolean),
)

engine = create_engine("sqlite:///:memory:")
metadata.create_all(engine)


class SAUserRepo(UserRepo):
    def __init__(self, connection: Connection, compiler: SACoreCompiler) -> None:
        self._connection = connection
        self._compiler = compiler

    def add_many(self, users: list[User]) -> None:
        self._connection.execute(
            users_table.insert().values([asdict(user) for user in users])
        )

    def select_satisfying(self, spec: Specification[User]) -> list[User]:
        stmt = self._compiler.compile(spec)
        result = self._connection.execute(stmt)
        return [User(*row) for row in result]

    def commit(self) -> None:
        self._connection.commit()

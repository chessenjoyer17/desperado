from demo.domain import ActiveInCountriesSpec, AdultUsersSpec, User
from demo.interactor import interactor
from demo.sa_repo import SAUserRepo, engine, users_table
from desperado.backends.sqlalchemy.core import SACoreCompiler, SACoreConfig
from desperado.engine import IREngine


def main() -> None:
    ir_enginge = IREngine()
    user_cfg = SACoreConfig.for_entity(
        entity_type=User,
        table=users_table,
        alias="u",
        order_by=("id",),
    )
    compiler = SACoreCompiler(
        engine=ir_enginge,
        spec_config={
            AdultUsersSpec: user_cfg,
            ActiveInCountriesSpec: user_cfg,
        },
    )
    with engine.connect() as connection:
        repo = SAUserRepo(connection, compiler)
        interactor(repo)


if __name__ == "__main__":
    main()

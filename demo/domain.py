from dataclasses import dataclass
from typing import Protocol

from desperado.base import Specification


@dataclass(frozen=True)
class User:
    id: int
    age: int
    country: str
    is_active: bool


class UserRepo(Protocol):
    def add_many(self, users: list[User]) -> None: ...
    def select_satisfying(self, spec: Specification[User]) -> list[User]: ...
    def commit(self) -> None: ...  # !!! ANTI-PATTERN !!!


@dataclass(frozen=True)
class AdultUsersSpec(Specification[User]):
    min_age: int

    def is_satisfied_by(self, candidate: User) -> bool:
        return candidate.age >= self.min_age


@dataclass(frozen=True)
class ActiveInCountriesSpec(Specification[User]):
    countries: tuple[str, ...]

    def is_satisfied_by(self, candidate: User) -> bool:
        return (candidate.is_active == True) and (candidate.country in self.countries)  # noqa: E712

from typing import Protocol, TypeVar

T = TypeVar("T")


class Specification(Protocol[T]):
    def is_satisfied_by(self, candidate: T) -> bool: ...

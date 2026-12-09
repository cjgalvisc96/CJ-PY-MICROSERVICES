"""Framework-agnostic domain exceptions shared by every service."""


class DomainError(Exception):
    pass


class DomainValidationError(DomainError):
    """A value object or entity invariant was violated."""


class EntityNotFoundError(DomainError):
    def __init__(self, entity: str, identifier: object) -> None:
        self.entity = entity
        self.identifier = identifier
        super().__init__(f"{entity} not found: {identifier}")


class ConflictError(DomainError):
    """The operation conflicts with the aggregate's current state."""


class DependencyError(DomainError):
    """A collaborator this operation needs is unavailable; the caller may retry."""

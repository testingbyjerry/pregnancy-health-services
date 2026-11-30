"""Database exception hierarchy preventing internal SQL and credential leakage."""


class DatabaseError(Exception):
    """Base exception for all database-related operations."""

    def __init__(self, message: str = "A database error occurred.") -> None:
        super().__init__(message)
        self.message = message


class EntityNotFoundError(DatabaseError):
    """Raised when a requested entity does not exist in the database."""

    def __init__(self, entity_name: str, identifier: str | int) -> None:
        super().__init__(f"{entity_name} with identifier '{identifier}' was not found.")
        self.entity_name = entity_name
        self.identifier = identifier


class DuplicateEntityError(DatabaseError):
    """Raised when an entity uniqueness constraint is violated."""

    def __init__(self, entity_name: str, identifier: str | int) -> None:
        super().__init__(f"{entity_name} with identifier '{identifier}' already exists.")
        self.entity_name = entity_name
        self.identifier = identifier


class DatabaseConnectionError(DatabaseError):
    """Raised when connecting to the database fails."""

    def __init__(self, message: str = "Unable to connect to the database.") -> None:
        super().__init__(message)

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Base


class BaseRepository[ModelType: Base]:
    """Base repository providing standardized synchronous SQLAlchemy 2.x persistence operations."""

    def __init__(self, session: Session, model: type[ModelType]) -> None:
        self.session = session
        self.model = model

    def get_by_id(self, entity_id: int) -> ModelType | None:
        """Fetch a single record by its internal primary key."""
        return self.session.get(self.model, entity_id)

    def list_all(self, skip: int = 0, limit: int = 100) -> list[ModelType]:
        """Fetch records with pagination."""
        stmt = select(self.model).offset(skip).limit(limit)
        return list(self.session.scalars(stmt).all())

    def create(self, entity: ModelType, auto_commit: bool = True) -> ModelType:
        """Persist a new entity instance."""
        self.session.add(entity)
        if auto_commit:
            self.session.commit()
            self.session.refresh(entity)
        else:
            self.session.flush()
        return entity

    def delete(self, entity_id: int, auto_commit: bool = True) -> bool:
        """Delete an entity by its primary key."""
        entity = self.get_by_id(entity_id)
        if entity is None:
            return False
        self.session.delete(entity)
        if auto_commit:
            self.session.commit()
        else:
            self.session.flush()
        return True

from sqlalchemy.orm import declarative_base
from sqlalchemy.types import TypeDecorator, CHAR, Text # Import Text for bind_expression
import sqlalchemy as sa # Import sa for sa.cast
import uuid

class UUIDType(TypeDecorator):
    """Platform-independent UUID type.

    Uses PostgreSQL's UUID type, otherwise uses
    CHAR(36), storing UUIDs as strings.
    """
    impl = CHAR(36)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        # Ensure value is a UUID object, then convert to string for storage
        if not isinstance(value, uuid.UUID):
            value = uuid.UUID(value)
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        # Ensure value is converted to UUID object
        if isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(value)

    def bind_expression(self, bindvalue):
        # Explicitly cast the bound value to TEXT for comparison
        # This prevents SQLAlchemy from trying to cast the column to UUID
        return sa.cast(bindvalue, Text)

Base = declarative_base()

__all__ = ["Base", "UUIDType"]
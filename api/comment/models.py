from sqlalchemy import TIMESTAMP, Column, ForeignKey, Integer, String, func
from datetime import datetime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from api.config.database import Base
import uuid


class Comment(Base):
    """Comment model."""

    __tablename__ = "comments"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    body = Column(String, unique=False, index=True, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), default=datetime.now())
    last_modified = Column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    product_id: Mapped[UUID] = mapped_column(ForeignKey("products.id"))
    likes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

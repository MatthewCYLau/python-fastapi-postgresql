from pydantic import BaseModel, ConfigDict, Field, model_validator
from datetime import datetime
import uuid


class CommentBase(BaseModel):
    product_id: uuid.UUID
    body: str
    likes: int = Field(default=0, ge=0)


class CommentUpdate(BaseModel):
    body: str | None = None
    likes: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_update_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        for field in self.__class__.model_fields:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class CommentResponse(CommentBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    last_modified: datetime

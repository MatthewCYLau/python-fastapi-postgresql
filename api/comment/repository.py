import uuid
from datetime import datetime

from sqlalchemy import bindparam, delete, func, select, text, update
from api.config.exception import NotFoundException
from api.config.logging import get_logger
from api.comment.models import Comment
from api.product.repository import ProductRepository

logger = get_logger(__name__)


class CommentRepository:
    """Repository for handling comment database operations."""

    def __init__(self, session):
        self.session = session

    def get_all(self) -> list[Comment]:
        query = select(Comment)
        result = self.session.execute(query)
        return list(result.scalars().all())

    def get_by_id(self, comment_id: str) -> Comment:
        query = select(Comment).where(Comment.id == comment_id)
        result = self.session.execute(query)
        comment = result.scalar_one_or_none()
        if not comment:
            raise NotFoundException(f"Comment with id {comment_id} not found")
        return comment

    def create(self, comment_data) -> Comment:
        ProductRepository(self.session).get_by_id(comment_data.product_id)
        comment = Comment(
            product_id=comment_data.product_id,
            body=comment_data.body,
            likes=comment_data.likes,
        )
        self.session.add(comment)
        self.session.commit()
        self.session.refresh(comment)

        logger.info(f"Created comment.")
        return comment

    def create_with_sql(self, comment_data) -> Comment:
        ProductRepository(self.session).get_by_id(comment_data.product_id)
        comment_id = uuid.uuid4()
        query = text(
            "INSERT INTO comments (id, product_id, body, likes, created_at) "
            "VALUES (:id, :product_id, :body, :likes, :created_at)"
        ).bindparams(
            bindparam("id", type_=Comment.id.type),
            bindparam("product_id", type_=Comment.product_id.type),
            bindparam("body", type_=Comment.body.type),
            bindparam("likes", type_=Comment.likes.type),
            bindparam("created_at", type_=Comment.created_at.type),
        )
        self.session.execute(
            query,
            {
                "id": comment_id,
                "product_id": comment_data.product_id,
                "body": comment_data.body,
                "likes": comment_data.likes,
                "created_at": datetime.now(),
            },
        )
        self.session.commit()

        comment = self.session.get(Comment, comment_id)
        if comment is None:
            raise RuntimeError("Created comment could not be retrieved")

        logger.info("Created comment using SQL.")
        return comment

    def delete_comment_by_id(self, comment_id: str) -> None:

        query = delete(Comment).where(Comment.id == comment_id)
        result = self.session.execute(query)

        if result.rowcount == 0:
            raise NotFoundException(f"Comment with id {comment_id} not found")

        self.session.commit()
        logger.info(f"Deleted comment with id {comment_id}")

    def update_by_id(self, comment_id: str, comment_data) -> Comment:
        update_data = comment_data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("No fields to update")

        query = update(Comment).where(Comment.id == comment_id).values(**update_data)
        result = self.session.execute(query)

        if result.rowcount == 0:
            raise NotFoundException(f"Comment with id {comment_id} not found")

        self.session.commit()
        return self.get_by_id(comment_id)

    def get_comments_group_by_product_id(self, product_id: str):
        query = (
            select(
                Comment.product_id,
                func.string_agg(Comment.body, ", ").label("comment_bodys"),
            )
            .group_by(Comment.product_id)
            .where(Comment.product_id == product_id)
        )
        result = self.session.execute(query)
        return list(result.all())

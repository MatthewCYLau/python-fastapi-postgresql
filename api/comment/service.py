from api.comment.models import Comment
from api.comment.repository import CommentRepository
from api.comment.schemas import CommentBase, CommentResponse, CommentUpdate


class CommentService:
    def __init__(self, repository: CommentRepository):
        self.repository = repository

    def create_comment(
        self, comment_data: CommentBase, use_sql: bool = False
    ) -> Comment:
        if use_sql:
            return self.repository.create_with_sql(comment_data)
        return self.repository.create(comment_data)

    def get_all_comments(
        self,
    ) -> list[CommentResponse]:
        comments = self.repository.get_all()
        return [CommentResponse.model_validate(comment) for comment in comments]

    def get_comment_by_id(self, comment_id: str) -> CommentResponse:
        comment = self.repository.get_by_id(comment_id)
        return CommentResponse.model_validate(comment)

    def update_comment_by_id(
        self, comment_id: str, comment_data: CommentUpdate
    ) -> CommentResponse:
        comment = self.repository.update_by_id(comment_id, comment_data)
        return CommentResponse.model_validate(comment)

    def delete_comment_by_id(self, comment_id: str) -> None:
        self.repository.delete_comment_by_id(comment_id)

    def get_comments_group_by_order_id(self, product_id: str):
        res = self.repository.get_comments_group_by_product_id(product_id)
        return [
            CommentBase.model_validate(
                {"product_id": i.product_id, "body": i.comment_bodys}
            )
            for i in res
        ]

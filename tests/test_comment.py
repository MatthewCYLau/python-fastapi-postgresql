import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.comment.repository import CommentRepository
from api.comment.schemas import CommentBase
from api.config.exception import NotFoundException

client = TestClient(app)


def mock_comment():
    return {
        "id": uuid.uuid4(),
        "product_id": uuid.uuid4(),
        "body": "A helpful comment",
        "likes": 0,
        "created_at": datetime.now(),
        "last_modified": datetime.now(),
    }


def test_get_comments(mocker):
    comment = mock_comment()
    mocker.patch(
        "api.comment.repository.CommentRepository.get_all", return_value=[comment]
    )

    response = client.get("/api/v1/comments/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["likes"] == 0
    assert response.json()[0]["last_modified"] == comment["last_modified"].isoformat()


def test_create_comment(mocker):
    comment = mock_comment()
    create = mocker.patch(
        "api.comment.repository.CommentRepository.create", return_value=comment
    )

    response = client.post(
        "/api/v1/comments/",
        json={"product_id": str(comment["product_id"]), "body": comment["body"]},
    )

    assert response.status_code == 201
    assert response.json()["id"] == str(comment["id"])
    assert response.json()["likes"] == 0
    create.assert_called_once()
    assert create.call_args.args[0].likes == 0


def test_create_comment_with_sql(mocker):
    comment = mock_comment()
    create_with_sql = mocker.patch(
        "api.comment.repository.CommentRepository.create_with_sql",
        return_value=comment,
    )
    create = mocker.patch("api.comment.repository.CommentRepository.create")

    response = client.post(
        "/api/v1/comments/?use_sql=true",
        json={"product_id": str(comment["product_id"]), "body": comment["body"]},
    )

    assert response.status_code == 201
    assert response.json()["id"] == str(comment["id"])
    create_with_sql.assert_called_once()
    create.assert_not_called()


def test_create_with_sql_binds_comment_values(mocker):
    comment_data = CommentBase(
        product_id=uuid.uuid4(),
        body="comment'); DROP TABLE comments; --",
    )
    session = mocker.Mock()
    created_comment = mocker.sentinel.comment
    session.get.return_value = created_comment
    repository = CommentRepository(session)

    result = repository.create_with_sql(comment_data)

    statement, parameters = session.execute.call_args.args
    assert statement.text == (
        "INSERT INTO comments (id, product_id, body, likes, created_at) "
        "VALUES (:id, :product_id, :body, :likes, :created_at)"
    )
    assert parameters["body"] == comment_data.body
    assert comment_data.body not in statement.text
    assert parameters["product_id"] == comment_data.product_id
    assert session.commit.call_count == 1
    assert result is created_comment


@pytest.mark.parametrize("use_sql", [False, True])
def test_create_comment_rejects_unknown_product(mocker, use_sql):
    session = mocker.Mock()
    session.execute.return_value.scalar_one_or_none.return_value = None
    repository = CommentRepository(session)
    comment_data = CommentBase(product_id=uuid.uuid4(), body="A helpful comment")

    with pytest.raises(NotFoundException, match="Product with id .* not found"):
        if use_sql:
            repository.create_with_sql(comment_data)
        else:
            repository.create(comment_data)

    session.commit.assert_not_called()


def test_get_comment_by_id(mocker):
    comment = mock_comment()
    mocker.patch(
        "api.comment.repository.CommentRepository.get_by_id", return_value=comment
    )

    response = client.get(f"/api/v1/comments/{comment['id']}")

    assert response.status_code == 200
    assert response.json()["body"] == comment["body"]


def test_update_comment_by_id(mocker):
    comment = mock_comment()
    comment["body"] = "An updated comment"
    mocker.patch(
        "api.comment.repository.CommentRepository.update_by_id", return_value=comment
    )

    response = client.patch(
        f"/api/v1/comments/{comment['id']}",
        json={"body": comment["body"]},
    )

    assert response.status_code == 200
    assert response.json()["body"] == "An updated comment"


def test_update_comment_likes(mocker):
    comment = mock_comment()
    comment["likes"] = 3
    update = mocker.patch(
        "api.comment.repository.CommentRepository.update_by_id", return_value=comment
    )

    response = client.patch(
        f"/api/v1/comments/{comment['id']}",
        json={"likes": 3},
    )

    assert response.status_code == 200
    assert response.json()["likes"] == 3
    assert update.call_args.args[1].likes == 3


def test_update_comment_likes_rejects_negative_value():
    response = client.patch(
        f"/api/v1/comments/{uuid.uuid4()}",
        json={"likes": -1},
    )

    assert response.status_code == 422


def test_delete_comment_by_id(mocker):
    mocker.patch(
        "api.comment.repository.CommentRepository.delete_comment_by_id",
        return_value=None,
    )

    response = client.delete(f"/api/v1/comments/{uuid.uuid4()}")

    assert response.status_code == 204

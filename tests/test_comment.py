import uuid
from datetime import datetime

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def mock_comment():
    return {
        "id": uuid.uuid4(),
        "product_id": uuid.uuid4(),
        "body": "A helpful comment",
        "created_at": datetime.now(),
    }


def test_get_comments(mocker):
    comment = mock_comment()
    mocker.patch(
        "api.comment.repository.CommentRepository.get_all", return_value=[comment]
    )

    response = client.get("/api/v1/comments/")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_create_comment(mocker):
    comment = mock_comment()
    mocker.patch(
        "api.comment.repository.CommentRepository.create", return_value=comment
    )

    response = client.post(
        "/api/v1/comments/",
        json={"product_id": str(comment["product_id"]), "body": comment["body"]},
    )

    assert response.status_code == 201
    assert response.json()["id"] == str(comment["id"])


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
        json={"product_id": str(comment["product_id"]), "body": comment["body"]},
    )

    assert response.status_code == 200
    assert response.json()["body"] == "An updated comment"


def test_delete_comment_by_id(mocker):
    mocker.patch(
        "api.comment.repository.CommentRepository.delete_comment_by_id",
        return_value=None,
    )

    response = client.delete(f"/api/v1/comments/{uuid.uuid4()}")

    assert response.status_code == 204

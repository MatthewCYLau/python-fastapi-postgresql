from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from api.config.security import verify_password
from api.product.models import Product
from api.seed import (
    SAMPLE_PASSWORD,
    SAMPLE_PRODUCTS,
    SAMPLE_USERS,
    TEST_USER,
    TEST_USER_PASSWORD,
    seed_data,
)
from api.user.models import User


def test_seed_data_is_idempotent():
    engine = create_engine("sqlite://")
    User.__table__.create(engine)
    Product.__table__.create(engine)

    with Session(engine) as session:
        seed_data(session)
        seed_data(session)

        assert session.scalar(select(func.count()).select_from(User)) == len(
            SAMPLE_USERS
        ) + 1
        assert session.scalar(select(func.count()).select_from(Product)) == len(
            SAMPLE_PRODUCTS
        )
        sample_users = session.scalars(
            select(User).where(User.email != TEST_USER[0])
        )
        assert all(
            verify_password(SAMPLE_PASSWORD, user.hashed_password)
            for user in sample_users
        )
        test_user = session.scalar(select(User).where(User.email == TEST_USER[0]))
        assert test_user is not None
        assert test_user.date_of_birth == TEST_USER[1]
        assert verify_password(TEST_USER_PASSWORD, test_user.hashed_password)

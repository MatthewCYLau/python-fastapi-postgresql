from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from api.config.security import verify_password
from api.product.models import Product
from api.seed import SAMPLE_PASSWORD, SAMPLE_PRODUCTS, SAMPLE_USERS, seed_data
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
        )
        assert session.scalar(select(func.count()).select_from(Product)) == len(
            SAMPLE_PRODUCTS
        )
        assert all(
            verify_password(SAMPLE_PASSWORD, user.hashed_password)
            for user in session.scalars(select(User))
        )

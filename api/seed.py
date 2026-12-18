from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.config.security import get_password_hash
from api.product.models import Product
from api.user.models import User


SAMPLE_USERS = (
    ("demo@example.com", date(1990, 1, 1), "GB"),
    ("shopper@example.com", date(1995, 6, 15), "US"),
)
SAMPLE_PASSWORD = "demo-password"

TEST_USER = ("1@example.com", date(1990, 4, 23), "GB")
TEST_USER_PASSWORD = "password"

SAMPLE_PRODUCTS = (
    ("Sample Notebook", 9.99),
    ("Sample Pen", 2.49),
    ("Sample Backpack", 39.99),
)


def seed_data(session: Session) -> None:
    """Insert sample users and products that are not already present."""
    for email, date_of_birth, country in SAMPLE_USERS:
        existing_user_id = session.scalar(
            select(User.id).where(User.email == email)
        )
        if existing_user_id is None:
            session.add(
                User(
                    email=email,
                    hashed_password=get_password_hash(SAMPLE_PASSWORD),
                    date_of_birth=date_of_birth,
                    role="basic",
                    country=country,
                )
            )

    email, date_of_birth, country = TEST_USER
    existing_test_user_id = session.scalar(select(User.id).where(User.email == email))
    if existing_test_user_id is None:
        session.add(
            User(
                email=email,
                hashed_password=get_password_hash(TEST_USER_PASSWORD),
                date_of_birth=date_of_birth,
                role="basic",
                country=country,
            )
        )

    for name, price in SAMPLE_PRODUCTS:
        existing_product_id = session.scalar(
            select(Product.id).where(Product.name == name)
        )
        if existing_product_id is None:
            session.add(Product(name=name, price=price))

    session.commit()

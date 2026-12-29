
from getpass import getpass

from app.database.session import Base, engine, SessionLocal
from app.models.user import User
from app.core.security import hash_password


def main():
    Base.metadata.create_all(bind=engine)

    email = input("Admin email: ").strip().lower()
    full_name = input("Admin full name: ").strip()
    password = getpass("Admin password (12+ characters): ")

    if not email or not full_name:
        raise SystemExit("Email and name are required.")

    if len(password) < 12:
        raise SystemExit(
            "Password must contain at least 12 characters."
        )

    db = SessionLocal()

    try:
        existing = db.query(User).filter(
            User.email == email
        ).first()

        if existing:
            raise SystemExit(
                "This email already exists."
            )

        admin = User(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            role="admin",
            is_active=True
        )

        db.add(admin)
        db.commit()

        print("Administrator created successfully.")

    finally:
        db.close()


if __name__ == "__main__":
    main()

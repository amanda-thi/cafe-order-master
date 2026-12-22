"""Create a staff account and cafe membership. There is no public sign-up.

python -m app.cli --cafe-slug kopi-a --cafe-name "Kopi A" --email a@example.com --name "Ani" --role ADMIN
"""

import argparse
import getpass
import re
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import get_engine
from app.models import Cafe, CafeMembership, Role, User

MIN_PASSWORD_LENGTH = 10


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Create a staff account and membership.")
    parser.add_argument("--cafe-slug", required=True)
    parser.add_argument("--cafe-name", help="required when the cafe does not exist yet")
    parser.add_argument("--timezone", default="Asia/Jakarta", help="used for a new cafe")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", help="required when the user does not exist yet")
    parser.add_argument("--role", required=True, choices=[role.value for role in Role])
    args = parser.parse_args(argv)

    email = args.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+", email):
        sys.exit("Invalid email.")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", args.cafe_slug):
        sys.exit("Slug must use lowercase letters, digits and single hyphens.")

    with Session(get_engine()) as db:
        cafe = db.scalar(select(Cafe).where(Cafe.slug == args.cafe_slug))
        if cafe is None:
            if not args.cafe_name:
                sys.exit("Cafe not found. Pass --cafe-name to create it.")
            cafe = Cafe(name=args.cafe_name, slug=args.cafe_slug, timezone=args.timezone)
            db.add(cafe)

        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            if not args.name:
                sys.exit("User not found. Pass --name to create it.")
            password = getpass.getpass("Password: ")
            if not MIN_PASSWORD_LENGTH <= len(password) <= 128:
                sys.exit(f"Password must be {MIN_PASSWORD_LENGTH}-128 characters.")
            if password != getpass.getpass("Repeat password: "):
                sys.exit("Passwords do not match.")
            user = User(email=email, full_name=args.name, password_hash=hash_password(password))
            db.add(user)

        db.flush()
        if db.scalar(select(CafeMembership).where(CafeMembership.cafe_id == cafe.id, CafeMembership.user_id == user.id)):
            sys.exit("This user already has a membership in this cafe.")
        db.add(CafeMembership(cafe_id=cafe.id, user_id=user.id, role=Role(args.role)))
        db.commit()
        print(f"{email} is now {args.role} of {cafe.slug} (cafe_id {cafe.id}).")


if __name__ == "__main__":
    main()

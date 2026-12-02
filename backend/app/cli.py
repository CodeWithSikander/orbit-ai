"""Trusted local setup commands; these commands are not exposed over HTTP."""

import argparse
from getpass import getpass
from pathlib import Path
import sys
from collections.abc import Sequence

from pydantic import ValidationError
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import DATABASE_URL, resolve_database_url
from app.core.exceptions import AppError
from app.db.engine import create_engine_for_url
from app.demo_seed import DemoSeedError, seed_demo_database
from app.models.user_model import UserModel
from app.schemas.auth_schema import UserRegister
from app.services.auth_service import auth_service


class SetupCommandError(ValueError):
    """Raised for invalid local setup input without echoing sensitive values."""


def build_admin_payload(full_name: str, email: str, password: str) -> UserRegister:
    """Validate first-admin input with the same schema as public registration."""
    try:
        return UserRegister.model_validate(
            {"full_name": full_name, "email": email, "password": password}
        )
    except ValidationError:
        raise SetupCommandError(
            "Invalid account details. Use a valid name and email, and a password "
            "of 8 to 128 characters that is not whitespace only."
        ) from None


def provision_initial_admin(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
) -> UserModel:
    """Create the initial admin using the shared auth service and password hash."""
    payload = build_admin_payload(full_name, email, password)
    return auth_service.create_initial_admin(db, payload)


def resolve_admin_database_url(value: str | None) -> str:
    """Require an explicit, already initialized database for admin provisioning."""
    if value is None or not value.strip():
        raise SetupCommandError("Supply an explicit --database-url target.")
    try:
        resolved_url = resolve_database_url(value)
        url = make_url(resolved_url)
    except (RuntimeError, ValueError):
        raise SetupCommandError(
            "The database URL is invalid or uses an unsupported backend."
        ) from None
    if url.get_backend_name() == "sqlite":
        if url.database in (None, "", ":memory:"):
            raise SetupCommandError(
                "Admin provisioning requires an existing SQLite database file."
            )
        if not Path(url.database).is_file():
            raise SetupCommandError(
                "The SQLite database file must already exist and be initialized."
            )
    return resolved_url


def _create_admin(args: argparse.Namespace) -> int:
    if not args.confirm_database_target:
        print(
            "Refusing admin provisioning without --confirm-database-target.",
            file=sys.stderr,
        )
        return 2
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print(
            "Run this command in an interactive terminal so the password stays hidden.",
            file=sys.stderr,
        )
        return 2
    try:
        database_url = resolve_admin_database_url(args.database_url)
    except SetupCommandError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    engine = None
    try:
        engine = create_engine_for_url(database_url)
        session_factory = sessionmaker(
            bind=engine,
            autocommit=False,
            autoflush=False,
        )
        with session_factory() as db:
            if auth_service.has_administrator(db):
                raise SetupCommandError("An administrator already exists.")

            full_name = input("Administrator full name: ")
            email = input("Administrator email: ")
            password = getpass("Administrator password: ")
            password_confirmation = getpass("Confirm administrator password: ")
            if password != password_confirmation:
                raise SetupCommandError("The password entries do not match.")

            provision_initial_admin(
                db,
                full_name=full_name,
                email=email,
                password=password,
            )
        print("Initial administrator created successfully.")
        return 0
    except SetupCommandError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except AppError as exc:
        print(exc.detail, file=sys.stderr)
        return 1
    except (SQLAlchemyError, RuntimeError):
        print(
            "Database setup failed. Verify the target and that its schema is initialized; "
            "database details were not printed.",
            file=sys.stderr,
        )
        return 1
    finally:
        if engine is not None:
            engine.dispose()


def _seed_demo(args: argparse.Namespace) -> int:
    try:
        seed_demo_database(
            args.database_url,
            configured_database_url=DATABASE_URL,
            confirmed=args.confirm_demo_seed,
        )
    except DemoSeedError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("Fictional demo data created in a new isolated SQLite database.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="Trusted local database setup commands for ORBIT AI.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_admin = subparsers.add_parser(
        "create-admin",
        help="Create the first administrator in an explicitly selected database.",
    )
    create_admin.add_argument(
        "--database-url",
        required=True,
        help="Explicit SQLite or PostgreSQL URL for an initialized database.",
    )
    create_admin.add_argument(
        "--confirm-database-target",
        action="store_true",
        help="Confirm that this is the intended administrator database.",
    )
    create_admin.set_defaults(handler=_create_admin)

    seed_demo = subparsers.add_parser(
        "seed-demo",
        help="Create a new SQLite demo database with fictional business records.",
    )
    seed_demo.add_argument(
        "--database-url",
        required=True,
        help="Explicit new SQLite file URL; existing files are always refused.",
    )
    seed_demo.add_argument(
        "--confirm-demo-seed",
        action="store_true",
        help="Explicitly opt in to creating and seeding the new demo database.",
    )
    seed_demo.set_defaults(handler=_seed_demo)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())

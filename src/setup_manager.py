"""Creates the System Manager account during setup: python -m src.setup_manager

There is no web page for this, because the account cannot be created publicly.
"""

import getpass

from pydantic import ValidationError

from . import database
from .auth import service
from .auth.routes import NewAccount


def main() -> None:
    path = database.database_path()
    database.create_tables(path)
    db = database.connect(path)
    try:
        if db.execute("SELECT 1 FROM users WHERE role = ?", (service.SYSTEM_MANAGER,)).fetchone():
            raise SystemExit("A System Manager account already exists.")
        try:
            account = NewAccount(
                name=input("Name: "),
                email=input("Email: "),
                password=getpass.getpass("Password (at least 8 characters): "),
            )
        except ValidationError as error:
            fields = ", ".join(str(problem["loc"][0]) for problem in error.errors())
            raise SystemExit(f"Not created. Check: {fields}.")
        try:
            service.create_user(db, account.name, account.email, account.password, service.SYSTEM_MANAGER)
        except service.EmailAlreadyUsed:
            raise SystemExit("Not created. This email is already registered.")
        print("System Manager account created.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

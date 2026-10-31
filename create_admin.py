"""
create_admin.py
One-time setup script: creates an admin account.
Run in the terminal with:  python create_admin.py

The password is typed hidden, is never saved in any file,
and is stored in the database only as a salted hash.
"""

import getpass

import auth
import database
from utils.validation import validate_admin_password, validate_admin_username


def main():
    database.init_db()

    if database.admin_count() > 0:
        answer = input("An admin already exists. Create another admin? (yes/no): ")
        if answer.strip().lower() != "yes":
            print("Cancelled. No changes were made.")
            return

    username = input("Admin username: ").strip().lower()
    problem = validate_admin_username(username)
    if problem:
        print(problem)
        return

    password = getpass.getpass("Admin password (hidden while typing): ")
    confirm = getpass.getpass("Confirm password: ")

    problem = validate_admin_password(password)
    if problem:
        print(problem)
        return
    if password != confirm:
        print("Passwords do not match.")
        return

    try:
        admin_id = database.create_admin(username, auth.hash_password(password))
    except database.DatabaseError as error:
        print(error)
        return

    if admin_id is None:
        print("That admin username already exists.")
    else:
        print(f"Admin '{username}' created successfully. You can now use the Admin Login page.")


if __name__ == "__main__":
    main()
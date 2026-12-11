import os
import re
from dotenv import load_dotenv
import mysql.connector
from mysql.connector import Error
from prettytable import PrettyTable

load_dotenv()

DB_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")


def get_db_name():
    """Return a safe database identifier from environment variables."""
    db_name = os.getenv("DB_NAME", "bank_management").strip()
    if not DB_NAME_PATTERN.match(db_name):
        raise ValueError(
            "Invalid DB_NAME. Use only letters, numbers, and underscores."
        )
    return db_name


def get_connection(include_db=True):
    """Create and return a MySQL connection using environment variables."""
    config = {
        "host": os.getenv("DB_HOST", "localhost").strip(),
        "user": os.getenv("DB_USER", "root").strip(),
        "password": os.getenv("DB_PASSWORD", ""),
    }
    if include_db:
        config["database"] = get_db_name()
    return mysql.connector.connect(**config)


def init_database():
    """Create the database and required tables if they do not exist."""
    db_name = get_db_name()

    bootstrap_conn = get_connection(include_db=False)
    try:
        cursor = bootstrap_conn.cursor()
        try:
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
            bootstrap_conn.commit()
        finally:
            cursor.close()
    finally:
        if bootstrap_conn.is_connected():
            bootstrap_conn.close()

    conn = get_connection(include_db=True)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                username VARCHAR(30) PRIMARY KEY,
                password VARCHAR(128) NOT NULL
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                acc_no INT PRIMARY KEY,
                name VARCHAR(50) NOT NULL,
                address VARCHAR(100) NOT NULL,
                contact_no BIGINT NOT NULL,
                total_balance INT NOT NULL DEFAULT 0
            )
            """
        )
        conn.commit()
    except Error:
        conn.close()
        raise
    finally:
        cursor.close()

    return conn


def prompt_int(message, min_value=None, max_value=None):
    """Prompt until a valid integer within bounds is entered."""
    while True:
        raw = input(message).strip()
        try:
            value = int(raw)
            if min_value is not None and value < min_value:
                print(f"Please enter a number greater than or equal to {min_value}.")
                continue
            if max_value is not None and value > max_value:
                print(f"Please enter a number less than or equal to {max_value}.")
                continue
            return value
        except ValueError:
            print("Invalid input. Please enter a whole number.")


def admin_login():
    """Verify operator/admin access before showing user auth or banking actions."""
    expected_id = os.getenv("ADMIN_ID", "admin")
    expected_pass = os.getenv("ADMIN_PASS", "admin123")

    for attempt in range(1, 4):
        print(f"\n--- ADMIN LOGIN (Attempt {attempt}/3) ---")
        admin_id = input("Enter Admin ID: ").strip()
        admin_pass = input("Enter Admin Password: ").strip()

        if admin_id == expected_id and admin_pass == expected_pass:
            print("\nAdmin authentication successful.\n")
            return True

        print("Invalid Admin credentials.")

    print("Too many failed attempts. Access denied.")
    return False


def signup(conn):
    """Register a new operator/user account. Returns True to proceed to login."""
    cursor = conn.cursor()
    try:
        while True:
            print("\n--- USER SIGN UP ---")
            username = input("Enter Username: ").strip()
            password = input("Enter Password: ").strip()

            if not username or not password:
                print("Username and password cannot be empty.")
                continue

            if len(username) > 30 or len(password) > 128:
                print("Username must be <= 30 chars and password <= 128 chars.")
                continue

            try:
                cursor.execute(
                    "INSERT INTO users (username, password) VALUES (%s, %s)",
                    (username, password),
                )
                conn.commit()
                print("\nSignup successful. Please log in to continue.")
                return True
            except Error as err:
                conn.rollback()
                if err.errno == 1062:
                    print("Username already exists. Try another one.")
                else:
                    print(f"Database error: {err}")
    finally:
        cursor.close()


def login(conn):
    """Authenticate a user. Returns 'menu', 'signup', or 'exit'."""
    cursor = conn.cursor()
    try:
        while True:
            print("\n--- USER LOGIN ---")
            username = input("Enter Username: ").strip()
            password = input("Enter Password: ").strip()

            cursor.execute(
                "SELECT username FROM users WHERE username = %s AND password = %s",
                (username, password),
            )
            user = cursor.fetchone()

            if user:
                print(f"\nWelcome, {user[0]}!")
                return "menu"

            print("Wrong username or password.")
            choice = input(
                "Press 1 to retry, 2 to sign up, or any other key to exit: "
            ).strip()
            if choice == "1":
                continue
            if choice == "2":
                return "signup"
            return "exit"
    finally:
        cursor.close()


def open_account(conn):
    print("\n--- OPEN NEW ACCOUNT ---")
    name = input("Enter Customer Name: ").strip()
    if not name or len(name) > 50:
        print("Name is required and must be 50 characters or fewer.")
        return

    acc_no = prompt_int("Enter Account Number: ", min_value=1)

    address = input("Enter Address: ").strip()
    if not address or len(address) > 100:
        print("Address is required and must be 100 characters or fewer.")
        return

    contact_no = prompt_int(
        "Enter Contact Number (10 digits): ",
        min_value=1000000000,
        max_value=9999999999,
    )
    balance = prompt_int("Enter Opening Balance (INR): ", min_value=0)

    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO accounts (acc_no, name, address, contact_no, total_balance)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (acc_no, name, address, contact_no, balance),
        )
        conn.commit()
        print("Account created successfully.")
    except Error as err:
        conn.rollback()
        if err.errno == 1062:
            print("An account with this account number already exists.")
        else:
            print(f"Could not create account: {err}")
    finally:
        cursor.close()


def deposit(conn):
    print("\n--- DEPOSIT AMOUNT ---")
    acc_no = prompt_int("Enter Account Number: ", min_value=1)
    amount = prompt_int("Enter Deposit Amount (INR): ", min_value=1)

    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT total_balance FROM accounts WHERE acc_no = %s",
            (acc_no,),
        )
        row = cursor.fetchone()
        if row is None:
            print("Account not found.")
            return

        cursor.execute(
            "UPDATE accounts SET total_balance = total_balance + %s WHERE acc_no = %s",
            (amount, acc_no),
        )
        conn.commit()

        cursor.execute(
            "SELECT total_balance FROM accounts WHERE acc_no = %s",
            (acc_no,),
        )
        updated = cursor.fetchone()

        table = PrettyTable(["Account No", "Updated Balance (INR)"])
        table.add_row([acc_no, updated[0]])
        print("Amount deposited successfully.")
        print(table)
    except Error as err:
        conn.rollback()
        print(f"Transaction failed: {err}")
    finally:
        cursor.close()


def withdraw(conn):
    print("\n--- WITHDRAW AMOUNT ---")
    acc_no = prompt_int("Enter Account Number: ", min_value=1)
    amount = prompt_int("Enter Withdraw Amount (INR): ", min_value=1)

    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT total_balance FROM accounts WHERE acc_no = %s",
            (acc_no,),
        )
        row = cursor.fetchone()
        if row is None:
            print("Account not found.")
            return

        current_balance = row[0]
        if amount > current_balance:
            print(f"Insufficient balance. Available balance: INR {current_balance}")
            return

        cursor.execute(
            "UPDATE accounts SET total_balance = total_balance - %s WHERE acc_no = %s",
            (amount, acc_no),
        )
        conn.commit()

        cursor.execute(
            "SELECT total_balance FROM accounts WHERE acc_no = %s",
            (acc_no,),
        )
        updated = cursor.fetchone()

        table = PrettyTable(["Account No", "Remaining Balance (INR)"])
        table.add_row([acc_no, updated[0]])
        print("Amount withdrawn successfully.")
        print(table)
    except Error as err:
        conn.rollback()
        print(f"Transaction failed: {err}")
    finally:
        cursor.close()


def balance_enquiry(conn):
    print("\n--- BALANCE ENQUIRY ---")
    acc_no = prompt_int("Enter Account Number: ", min_value=1)

    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT acc_no, name, total_balance FROM accounts WHERE acc_no = %s",
            (acc_no,),
        )
        row = cursor.fetchone()
        if row:
            table = PrettyTable(["Account No", "Name", "Balance (INR)"])
            table.add_row(row)
            print(table)
        else:
            print("Account not found.")
    except Error as err:
        print(f"Could not fetch balance: {err}")
    finally:
        cursor.close()


def customer_details(conn):
    print("\n--- CUSTOMER DETAILS ---")
    acc_no = prompt_int("Enter Account Number: ", min_value=1)

    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT acc_no, name, address, contact_no, total_balance FROM accounts WHERE acc_no = %s",
            (acc_no,),
        )
        row = cursor.fetchone()
        if row:
            table = PrettyTable(["Acc No", "Name", "Address", "Contact", "Balance (INR)"])
            table.add_row(row)
            print(table)
        else:
            print("Account not found.")
    except Error as err:
        print(f"Could not fetch customer details: {err}")
    finally:
        cursor.close()


def update_contact(conn):
    print("\n--- UPDATE CONTACT NUMBER ---")
    acc_no = prompt_int("Enter Account Number: ", min_value=1)
    new_contact = prompt_int(
        "Enter New Contact Number (10 digits): ",
        min_value=1000000000,
        max_value=9999999999,
    )

    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE accounts SET contact_no = %s WHERE acc_no = %s",
            (new_contact, acc_no),
        )
        conn.commit()
        if cursor.rowcount == 0:
            print("Account not found.")
        else:
            print("Contact number updated successfully.")
    except Error as err:
        conn.rollback()
        print(f"Update failed: {err}")
    finally:
        cursor.close()


def close_account(conn):
    print("\n--- CLOSE ACCOUNT ---")
    acc_no = prompt_int("Enter Account Number: ", min_value=1)
    confirm = input(f"Are you sure you want to close account {acc_no}? (y/n): ").strip().lower()
    if confirm != "y":
        print("Operation cancelled.")
        return

    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM accounts WHERE acc_no = %s", (acc_no,))
        conn.commit()
        if cursor.rowcount > 0:
            print("Account closed successfully.")
        else:
            print("Account not found.")
    except Error as err:
        conn.rollback()
        print(f"Could not close account: {err}")
    finally:
        cursor.close()


def show_all(conn):
    print("\n--- ALL ACCOUNTS ---")
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT acc_no, name, address, contact_no, total_balance FROM accounts ORDER BY acc_no"
        )
        rows = cursor.fetchall()
        if rows:
            table = PrettyTable(["Acc No", "Name", "Address", "Contact", "Balance (INR)"])
            for row in rows:
                table.add_row(row)
            print(table)
        else:
            print("No account records found.")
    except Error as err:
        print(f"Could not load accounts: {err}")
    finally:
        cursor.close()


def main_menu(conn):
    actions = {
        "1": lambda: open_account(conn),
        "2": lambda: deposit(conn),
        "3": lambda: withdraw(conn),
        "4": lambda: balance_enquiry(conn),
        "5": lambda: customer_details(conn),
        "6": lambda: update_contact(conn),
        "7": lambda: close_account(conn),
        "8": lambda: show_all(conn),
    }

    while True:
        print(
            """
=========================================
          BANK MANAGEMENT MENU
=========================================
1. Open New Account
2. Deposit Amount
3. Withdraw Amount
4. Balance Enquiry
5. Customer Details
6. Update Contact Number
7. Close Account
8. Show All Accounts
9. Exit
========================================="""
        )
        choice = input("Enter your choice (1-9): ").strip()
        if choice == "9":
            print("Program closed.")
            break
        action = actions.get(choice)
        if action:
            action()
        else:
            print("Invalid choice. Please select an option from 1 to 9.")


def main():
    print("\n==========================================")
    print("          BANK MANAGEMENT SYSTEM")
    print("     Python + MySQL Console Application")
    print("==========================================")

    if not admin_login():
        print("\nProgram terminated.")
        return

    conn = None
    try:
        conn = init_database()
    except (Error, ValueError) as err:
        print(f"Database initialization failed: {err}")
        return

    try:
        while True:
            print("\n1. User Sign Up")
            print("2. User Login")
            print("3. Exit")
            choice = input("Enter choice (1-3): ").strip()

            if choice == "1":
                if signup(conn):
                    next_step = login(conn)
                    if next_step == "menu":
                        main_menu(conn)
                        break
                    if next_step == "signup":
                        continue
                    print("Exiting. Thank you!")
                    break
            elif choice == "2":
                next_step = login(conn)
                if next_step == "menu":
                    main_menu(conn)
                    break
                if next_step == "signup":
                    continue
                print("Exiting. Thank you!")
                break
            elif choice == "3":
                print("Program terminated.")
                break
            else:
                print("Invalid choice. Enter 1, 2, or 3.")
    finally:
        if conn and conn.is_connected():
            conn.close()


if __name__ == "__main__":
    main()
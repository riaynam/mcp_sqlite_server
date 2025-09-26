"""
SQLite Employees CRUD (tweaked version)

Small quality-of-life tweaks while keeping behavior the same:
- Connection now enables row_factory (named columns) and foreign key pragma.
- Light input helpers (prompt_int) and safer formatting in listing.
- Email normalized to lowercase on create/update.
- Simple constraints in schema (non-negative salary).
- Confirm delete by typing YES.
"""

import os
import sqlite3
from datetime import datetime
from typing import Optional

DB_FILE = os.path.join(os.path.dirname(__file__), "employees.db")


# ---------- DB / SCHEMA ----------

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row  # allows row["column"] access
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def initialize_schema() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                first_name TEXT NOT NULL,
                last_name  TEXT NOT NULL,
                email      TEXT NOT NULL UNIQUE,
                department TEXT,
                salary     REAL CHECK (salary IS NULL OR salary >= 0),
                hired_at   TEXT NOT NULL
            )
            """
        )


# ---------- CRUD ----------

def create_employee(
    first_name: str,
    last_name: str,
    email: str,
    department: Optional[str] | None,
    salary: Optional[float] | None
) -> int:
    hired_at = datetime.utcnow().isoformat(timespec="seconds")
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO employees(first_name, last_name, email, department, salary, hired_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                first_name.strip(),
                last_name.strip(),
                email.strip().lower(),  # normalize
                (department or "").strip() or None,
                salary,
                hired_at,
            ),
        )
        return cur.lastrowid


def list_employees() -> list[sqlite3.Row]:
    with get_connection() as conn:
        cur = conn.execute(
            """
            SELECT id, first_name, last_name, email, department, salary, hired_at
            FROM employees
            ORDER BY id
            """
        )
        return cur.fetchall()


def get_employee_by_id(emp_id: int) -> sqlite3.Row | None:
    with get_connection() as conn:
        cur = conn.execute(
            """
            SELECT id, first_name, last_name, email, department, salary, hired_at
            FROM employees
            WHERE id = ?
            """,
            (emp_id,),
        )
        return cur.fetchone()


def update_employee(
    emp_id: int,
    first_name: Optional[str] | None = None,
    last_name: Optional[str] | None = None,
    email: Optional[str] | None = None,
    department: Optional[str] | None = None,
    salary: Optional[float] | None = None
) -> bool:
    # Build dynamic update
    fields: list[str] = []
    values: list[object] = []

    if first_name is not None and first_name.strip() != "":
        fields.append("first_name = ?")
        values.append(first_name.strip())

    if last_name is not None and last_name.strip() != "":
        fields.append("last_name = ?")
        values.append(last_name.strip())

    if email is not None and email.strip() != "":
        fields.append("email = ?")
        values.append(email.strip().lower())  # normalize

    if department is not None:
        department = department.strip()
        fields.append("department = ?")
        values.append(department or None)

    if salary is not None:
        fields.append("salary = ?")
        values.append(salary)

    if not fields:
        return False

    values.append(emp_id)
    with get_connection() as conn:
        cur = conn.execute(f"UPDATE employees SET {', '.join(fields)} WHERE id = ?", values)
        return cur.rowcount > 0


def delete_employee(emp_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
        return cur.rowcount > 0


# ---------- INPUT HELPERS ----------

def prompt_nonempty(prompt: str) -> str:
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("Value cannot be empty. Try again.")


def prompt_optional(prompt: str) -> str | None:
    value = input(prompt).strip()
    return value if value != "" else None


def prompt_float(prompt: str, allow_empty: bool = False) -> float | None:
    while True:
        raw = input(prompt).strip()
        if allow_empty and raw == "":
            return None
        try:
            return float(raw)
        except ValueError:
            print("Please enter a valid number.")


def prompt_int(prompt: str, allow_empty: bool = False) -> int | None:
    while True:
        raw = input(prompt).strip()
        if allow_empty and raw == "":
            return None
        try:
            return int(raw)
        except ValueError:
            print("Please enter a valid integer.")


# ---------- PRESENTATION ----------

def _fmt(s: str | None, width: int) -> str:
    s = "" if s is None else str(s)
    return (s[:width]).ljust(width)


def print_employees(rows: list[sqlite3.Row] | list[tuple]) -> None:
    if not rows:
        print("No employees found.")
        return

    print()
    header = (
        f"{'ID':>4} | {'Name':<22} | {'Email':<28} | {'Department':<16} | {'Salary':>10} | {'Hired At'}"
    )
    print(header)
    print("-" * len(header))

    for r in rows:
        # Support both Row and tuple
        if isinstance(r, sqlite3.Row):
            emp_id = r["id"]
            first_name = r["first_name"]
            last_name = r["last_name"]
            email = r["email"]
            department = r["department"]
            salary = r["salary"]
            hired_at = r["hired_at"]
        else:
            emp_id, first_name, last_name, email, department, salary, hired_at = r

        name = _fmt(f"{first_name} {last_name}", 22)
        email_fmt = _fmt(email, 28)
        dept_fmt = _fmt(department, 16)
        salary_fmt = "" if salary is None else f"{salary:,.2f}"
        print(f"{emp_id:>4} | {name} | {email_fmt} | {dept_fmt} | {salary_fmt:>10} | {hired_at}")


# ---------- MENU / ACTIONS ----------

def menu_loop() -> None:
    actions = {
        "1": action_create,
        "2": action_list,
        "3": action_get,
        "4": action_update,
        "5": action_delete,
        "0": action_quit,
    }
    while True:
        print("\nEmployees - CRUD Menu")
        print("1) Create employee")
        print("2) List employees")
        print("3) Get employee by ID")
        print("4) Update employee")
        print("5) Delete employee")
        print("0) Quit")
        choice = input("Select an option: ").strip()
        action = actions.get(choice)
        if action:
            try:
                if action():
                    break
            except KeyboardInterrupt:
                print("\nCancelled.")
        else:
            print("Invalid choice. Try again.")


def action_create() -> bool:
    print("\nCreate Employee")
    first_name = prompt_nonempty("First name: ")
    last_name = prompt_nonempty("Last name: ")
    email = prompt_nonempty("Email: ")
    department = prompt_optional("Department (optional): ")
    salary = prompt_float("Salary (optional): ", allow_empty=True)
    try:
        emp_id = create_employee(first_name, last_name, email, department, salary)
        print(f"Created employee with ID {emp_id}.")
    except sqlite3.IntegrityError as exc:
        print(f"Error: {exc}")
    return False


def action_list() -> bool:
    print("\nAll Employees")
    rows = list_employees()
    print_employees(rows)
    return False


def action_get() -> bool:
    print("\nGet Employee by ID")
    emp_id = prompt_int("ID: ")
    if emp_id is None:
        print("Invalid ID.")
        return False
    row = get_employee_by_id(emp_id)
    if row:
        print_employees([row])
    else:
        print("Employee not found.")
    return False


def action_update() -> bool:
    print("\nUpdate Employee")
    emp_id = prompt_int("ID to update: ")
    if emp_id is None:
        print("Invalid ID.")
        return False
    if not get_employee_by_id(emp_id):
        print("Employee not found.")
        return False
    print("Leave fields blank to keep current value.")
    first_name = prompt_optional("New first name: ")
    last_name = prompt_optional("New last name: ")
    email = prompt_optional("New email: ")
    department = prompt_optional("New department: ")
    salary = prompt_float("New salary (blank to skip): ", allow_empty=True)
    changed = update_employee(emp_id, first_name, last_name, email, department, salary)
    if changed:
        print("Employee updated.")
    else:
        print("Nothing to update.")
    return False


def action_delete() -> bool:
    print("\nDelete Employee")
    emp_id = prompt_int("ID to delete: ")
    if emp_id is None:
        print("Invalid ID.")
        return False
    confirm = input("Type 'YES' to confirm delete: ").strip()
    if confirm != "YES":
        print("Cancelled.")
        return False
    if delete_employee(emp_id):
        print("Employee deleted.")
    else:
        print("Employee not found.")
    return False


def action_quit() -> bool:
    print("Goodbye!")
    return True


# ---------- ENTRY POINT ----------

def main() -> None:
    initialize_schema()
    print(f"Using database: {DB_FILE}")
    menu_loop()


if __name__ == "__main__":
    main()
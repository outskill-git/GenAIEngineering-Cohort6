
import sqlite3
from pathlib import Path
from datetime import date
from werkzeug.security import generate_password_hash


DB_PATH = Path(__file__).resolve().parent / "hr_system.db"


# ==========================================
# 1. DATABASE CONNECTION
# ==========================================

def get_db_connection():

    conn = sqlite3.connect(DB_PATH, timeout=10)

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    return conn


# ==========================================
# 2. CREATE DATABASE TABLES
# ==========================================

def init_db():

    conn = get_db_connection()

    try:

        conn.executescript("""

        CREATE TABLE IF NOT EXISTS users (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,

            role TEXT NOT NULL CHECK (
                role IN ('employee', 'manager', 'hr', 'admin')
            ),

            is_active INTEGER NOT NULL DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP

        );


        CREATE TABLE IF NOT EXISTS employees (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            employee_code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            designation TEXT,
            joining_date DATE,
            manager_id INTEGER,

            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (manager_id) REFERENCES employees(id)

        );


        CREATE TABLE IF NOT EXISTS leave_balances (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,

            leave_type TEXT NOT NULL CHECK (
                leave_type IN ('casual', 'sick', 'earned')
            ),

            allocated REAL NOT NULL DEFAULT 0,
            used REAL NOT NULL DEFAULT 0,
            pending REAL NOT NULL DEFAULT 0,
            year INTEGER NOT NULL,

            CHECK (allocated >= 0),
            CHECK (used >= 0),
            CHECK (pending >= 0),
            CHECK (used + pending <= allocated),

            UNIQUE (employee_id, leave_type, year),

            FOREIGN KEY (employee_id) REFERENCES employees(id)

        );


        CREATE TABLE IF NOT EXISTS leave_requests (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,

            leave_type TEXT NOT NULL CHECK (
                leave_type IN ('casual', 'sick', 'earned')
            ),

            start_date DATE NOT NULL,
            end_date DATE NOT NULL,
            total_days REAL NOT NULL CHECK (total_days > 0),
            reason TEXT NOT NULL,

            status TEXT NOT NULL DEFAULT 'pending' CHECK (
                status IN (
                    'pending',
                    'approved',
                    'rejected',
                    'cancelled'
                )
            ),

            approver_id INTEGER,
            comments TEXT,

            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            CHECK (end_date >= start_date),

            FOREIGN KEY (employee_id) REFERENCES employees(id),
            FOREIGN KEY (approver_id) REFERENCES employees(id)

        );


        CREATE TABLE IF NOT EXISTS hr_requests (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            subject TEXT NOT NULL,
            description TEXT NOT NULL,

            priority TEXT NOT NULL DEFAULT 'normal' CHECK (
                priority IN ('low', 'normal', 'high', 'urgent')
            ),

            status TEXT NOT NULL DEFAULT 'open' CHECK (
                status IN (
                    'open',
                    'in_progress',
                    'pending_approval',
                    'approved',
                    'rejected',
                    'resolved',
                    'closed'
                )
            ),

            assigned_to INTEGER,
            resolution TEXT,

            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (employee_id) REFERENCES employees(id),
            FOREIGN KEY (assigned_to) REFERENCES employees(id)

        );


        CREATE TABLE IF NOT EXISTS approvals (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            leave_request_id INTEGER,
            hr_request_id INTEGER,
            approver_id INTEGER NOT NULL,

            decision TEXT NOT NULL CHECK (
                decision IN ('approved', 'rejected')
            ),

            comments TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            CHECK (
                (leave_request_id IS NOT NULL
                    AND hr_request_id IS NULL)
                OR
                (leave_request_id IS NULL
                    AND hr_request_id IS NOT NULL)
            ),

            FOREIGN KEY (leave_request_id)
                REFERENCES leave_requests(id),

            FOREIGN KEY (hr_request_id)
                REFERENCES hr_requests(id),

            FOREIGN KEY (approver_id)
                REFERENCES employees(id)

        );


        CREATE TABLE IF NOT EXISTS notifications (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (employee_id) REFERENCES employees(id)

        );


        CREATE TABLE IF NOT EXISTS holidays (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            holiday_date DATE UNIQUE NOT NULL

        );


        CREATE TABLE IF NOT EXISTS audit_logs (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            details TEXT,
            source TEXT DEFAULT 'web',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (user_id) REFERENCES users(id)

        );


        CREATE INDEX IF NOT EXISTS idx_employee_manager
        ON employees(manager_id);

        CREATE INDEX IF NOT EXISTS idx_leave_employee
        ON leave_requests(employee_id);

        CREATE INDEX IF NOT EXISTS idx_leave_approver
        ON leave_requests(approver_id, status);

        CREATE INDEX IF NOT EXISTS idx_hr_employee
        ON hr_requests(employee_id);

        CREATE INDEX IF NOT EXISTS idx_hr_assignee
        ON hr_requests(assigned_to, status);

        """)

        conn.commit()

        print("Database tables created successfully.")

    finally:

        conn.close()


# ==========================================
# 3. INSERT SAMPLE EMPLOYEES
# ==========================================

def seed_database():

    conn = get_db_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        existing_user = conn.execute(
            "SELECT id FROM users LIMIT 1"
        ).fetchone()

        if existing_user:

            print("Sample data already exists.")
            return


        def create_employee(
            name,
            email,
            role,
            employee_code,
            department,
            designation,
            manager_id=None
        ):

            password_hash = generate_password_hash("Demo@123")

            cursor = conn.execute("""

                INSERT INTO users (
                    email,
                    password_hash,
                    role
                )

                VALUES (?, ?, ?)

            """, (
                email,
                password_hash,
                role
            ))

            user_id = cursor.lastrowid

            cursor = conn.execute("""

                INSERT INTO employees (
                    user_id,
                    employee_code,
                    name,
                    department,
                    designation,
                    joining_date,
                    manager_id
                )

                VALUES (?, ?, ?, ?, ?, ?, ?)

            """, (
                user_id,
                employee_code,
                name,
                department,
                designation,
                "2024-01-01",
                manager_id
            ))

            return cursor.lastrowid


        # Admin

        admin_id = create_employee(
            "System Admin",
            "admin@company.com",
            "admin",
            "EMP001",
            "Administration",
            "Administrator"
        )


        # HR

        hr_id = create_employee(
            "Priya Sharma",
            "hr@company.com",
            "hr",
            "EMP002",
            "Human Resources",
            "HR Manager"
        )


        # Managers

        manager1_id = create_employee(
            "Rahul Verma",
            "manager@company.com",
            "manager",
            "EMP003",
            "Engineering",
            "Engineering Manager"
        )

        manager2_id = create_employee(
            "Neha Singh",
            "manager2@company.com",
            "manager",
            "EMP004",
            "Finance",
            "Finance Manager"
        )


        # Employees

        employee1_id = create_employee(
            "Amit Kumar",
            "employee@company.com",
            "employee",
            "EMP005",
            "Engineering",
            "Software Engineer",
            manager1_id
        )

        employee2_id = create_employee(
            "Sneha Gupta",
            "employee2@company.com",
            "employee",
            "EMP006",
            "Engineering",
            "Data Analyst",
            manager1_id
        )

        employee3_id = create_employee(
            "Rohit Mehta",
            "employee3@company.com",
            "employee",
            "EMP007",
            "Finance",
            "Finance Analyst",
            manager2_id
        )


        employee_ids = [
            admin_id,
            hr_id,
            manager1_id,
            manager2_id,
            employee1_id,
            employee2_id,
            employee3_id
        ]


        # ==================================
        # 4. ALLOCATE SAMPLE LEAVE BALANCES
        # ==================================

        leave_types = {
            "casual": 12,
            "sick": 10,
            "earned": 18
        }

        current_year = date.today().year

        for employee_id in employee_ids:

            for leave_type, allocated in leave_types.items():

                conn.execute("""

                    INSERT INTO leave_balances (
                        employee_id,
                        leave_type,
                        allocated,
                        used,
                        pending,
                        year
                    )

                    VALUES (?, ?, ?, ?, ?, ?)

                """, (
                    employee_id,
                    leave_type,
                    allocated,
                    0,
                    0,
                    current_year
                ))


        # ==================================
        # 5. SAMPLE COMPANY HOLIDAYS
        # ==================================

        holidays = [

            ("Republic Day", f"{current_year}-01-26"),

            ("Independence Day", f"{current_year}-08-15"),

            ("Gandhi Jayanti", f"{current_year}-10-02"),

            ("Christmas", f"{current_year}-12-25")

        ]

        conn.executemany("""

            INSERT OR IGNORE INTO holidays (
                name,
                holiday_date
            )

            VALUES (?, ?)

        """, holidays)


        # ==================================
        # 6. SAMPLE NOTIFICATIONS
        # ==================================

        for employee_id in employee_ids:

            conn.execute("""

                INSERT INTO notifications (
                    employee_id,
                    title,
                    message
                )

                VALUES (?, ?, ?)

            """, (
                employee_id,
                "Welcome",
                "Welcome to the AI HR Management System."
            ))


        conn.commit()

        print("Sample employees created successfully.")
        print("Leave balances allocated successfully.")
        print("Sample holidays created successfully.")
        print("Notifications created successfully.")

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# ==========================================
# 7. VERIFY DATABASE
# ==========================================

def verify_database():

    conn = get_db_connection()

    try:

        employees = conn.execute("""

            SELECT
                e.employee_code,
                e.name,
                u.email,
                u.role,
                e.department,
                m.name AS manager_name

            FROM employees e

            JOIN users u
                ON e.user_id = u.id

            LEFT JOIN employees m
                ON e.manager_id = m.id

            ORDER BY e.id

        """).fetchall()

        print("\n========== EMPLOYEES ==========\n")

        for employee in employees:

            print(dict(employee))


        tables = conn.execute("""

            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'

        """).fetchall()

        print("\n========== TABLES ==========\n")

        for table in tables:

            print(table["name"])

    finally:

        conn.close()


# ==========================================
# 8. RUN DATABASE INITIALIZATION
# ==========================================

if __name__ == "__main__":

    init_db()
    seed_database()
    verify_database()

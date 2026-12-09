
from functools import wraps

from flask import jsonify, redirect, url_for, request

from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    current_user
)

from werkzeug.security import check_password_hash

from database import get_db_connection


# ==========================================
# 1. FLASK LOGIN MANAGER
# ==========================================

login_manager = LoginManager()


# ==========================================
# 2. ROLE-BASED PERMISSIONS
# ==========================================

COMMON_PERMISSIONS = {

    "view_own_profile",
    "view_own_leave_balance",
    "view_own_leaves",
    "apply_leave",
    "cancel_own_leave",
    "create_hr_request",
    "view_own_hr_requests",
    "search_company_policy",
    "view_holidays",
    "view_notifications"

}


ROLE_PERMISSIONS = {

    "employee": COMMON_PERMISSIONS.copy(),

    "manager": COMMON_PERMISSIONS | {

        "view_team_members",
        "view_team_leaves",
        "view_pending_approvals",
        "approve_leave",
        "reject_leave",
        "approve_hr_request",
        "reject_hr_request"

    },

    "hr": COMMON_PERMISSIONS | {

        "view_all_employees",
        "view_team_members",
        "view_team_leaves",
        "view_all_leaves",
        "view_pending_approvals",
        "approve_leave",
        "reject_leave",
        "update_employee",
        "allocate_leave",
        "view_all_hr_requests",
        "assign_hr_request",
        "approve_hr_request",
        "reject_hr_request",
        "resolve_hr_request",
        "manage_company_policy",
        "view_hr_reports"

    },

    "admin": COMMON_PERMISSIONS | {

        "create_user",
        "view_users",
        "update_user",
        "assign_role",
        "deactivate_user",
        "view_audit_logs"

    }

}


# ==========================================
# 3. USER SESSION CLASS
# ==========================================

class User(UserMixin):

    def __init__(self, data):

        self.id = data["id"]
        self.email = data["email"]
        self.role = data["role"]

        self.employee_id = data["employee_id"]
        self.employee_code = data["employee_code"]

        self.name = data["name"]
        self.department = data["department"]
        self.designation = data["designation"]

        self.manager_id = data["manager_id"]

        self.active = bool(data["is_active"])


    @property
    def is_active(self):

        return self.active


    def get_permissions(self):

        return ROLE_PERMISSIONS.get(
            self.role,
            set()
        )


    def has_permission(self, permission):

        return permission in self.get_permissions()


    def to_dict(self):

        return {

            "user_id": self.id,
            "employee_id": self.employee_id,
            "employee_code": self.employee_code,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "department": self.department,
            "designation": self.designation,
            "manager_id": self.manager_id,
            "permissions": sorted(self.get_permissions())

        }


# ==========================================
# 4. INITIALIZE AUTHENTICATION
# ==========================================

def init_auth(app):

    login_manager.init_app(app)

    login_manager.login_view = "login"

    login_manager.session_protection = "strong"


# ==========================================
# 5. LOAD USER FROM DATABASE
# ==========================================

@login_manager.user_loader
def load_user(user_id):

    conn = get_db_connection()

    try:

        user = conn.execute("""

            SELECT

                u.id,
                u.email,
                u.role,
                u.is_active,

                e.id AS employee_id,
                e.employee_code,
                e.name,
                e.department,
                e.designation,
                e.manager_id

            FROM users u

            JOIN employees e
                ON u.id = e.user_id

            WHERE u.id = ?
            AND u.is_active = 1

        """, (user_id,)).fetchone()


        if user:

            return User(user)

        return None

    finally:

        conn.close()


# ==========================================
# 6. AUTHENTICATE USER
# ==========================================

def authenticate_user(email, password):

    if not isinstance(email, str):
        return None

    if not isinstance(password, str):
        return None

    email = email.strip().lower()

    if not email or not password:

        return None


    conn = get_db_connection()

    try:

        user = conn.execute("""

            SELECT
                id,
                password_hash,
                is_active

            FROM users

            WHERE email = ?

        """, (email,)).fetchone()


        if not user:

            return None


        if not user["is_active"]:

            return None


        if not check_password_hash(
            user["password_hash"],
            password
        ):

            return None


        return load_user(user["id"])

    finally:

        conn.close()


# ==========================================
# 7. LOGIN USER
# ==========================================

def login_employee(email, password):

    user = authenticate_user(email, password)

    if not user:

        return {

            "success": False,
            "message": "Invalid email or password"

        }


    if not login_user(user, remember=False):

        return {

            "success": False,
            "message": "Unable to log in"

        }


    return {

        "success": True,
        "message": "Login successful",
        "user": user.to_dict()

    }


# ==========================================
# 8. LOGOUT USER
# ==========================================

def logout_employee():

    logout_user()

    return {

        "success": True,
        "message": "Logout successful"

    }


# ==========================================
# 9. ROLE-BASED ACCESS DECORATOR
# ==========================================

def role_required(*allowed_roles):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            if not current_user.is_authenticated:

                return jsonify({

                    "success": False,
                    "message": "Authentication required"

                }), 401


            if current_user.role not in allowed_roles:

                return jsonify({

                    "success": False,
                    "message": "Access denied"

                }), 403


            return function(*args, **kwargs)

        return wrapper

    return decorator


# ==========================================
# 10. PERMISSION-BASED DECORATOR
# ==========================================

def permission_required(permission):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            if not current_user.is_authenticated:

                return jsonify({

                    "success": False,
                    "message": "Authentication required"

                }), 401


            if not current_user.has_permission(permission):

                return jsonify({

                    "success": False,
                    "message": "Permission denied"

                }), 403


            return function(*args, **kwargs)

        return wrapper

    return decorator


# ==========================================
# 11. RECORD-LEVEL ACCESS CONTROL
# ==========================================

def can_access_employee(user, employee_id):

    if not user.is_authenticated:

        return False


    if user.employee_id == employee_id:

        return True


    conn = get_db_connection()

    try:

        employee = conn.execute("""

            SELECT id, manager_id

            FROM employees

            WHERE id = ?

        """, (employee_id,)).fetchone()


        if not employee:

            return False


        # HR can access employee records

        if user.role == "hr":

            return True


        # Manager can access direct reports only

        if user.role == "manager":

            return employee["manager_id"] == user.employee_id


        # Employees and admins cannot access
        # other employees' private HR records

        return False

    finally:

        conn.close()


# ==========================================
# 12. GET AUTHENTICATED USER CONTEXT
# ==========================================

def get_user_context():

    if not current_user.is_authenticated:

        return None


    return current_user.to_dict()


# ==========================================
# 13. TOOL PERMISSION VALIDATION
# ==========================================

def validate_tool_permission(user, permission):

    if not user.is_authenticated:

        return False


    if not user.is_active:

        return False


    return user.has_permission(permission)


# ==========================================
# 14. UNAUTHORIZED REQUEST HANDLER
# ==========================================

@login_manager.unauthorized_handler
def unauthorized():

    if request.path.startswith("/api/"):

        return jsonify({

            "success": False,
            "message": "Please log in first"

        }), 401


    return redirect(url_for("login"))

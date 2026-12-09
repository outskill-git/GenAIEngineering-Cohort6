
import os

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    jsonify
)

from flask_login import (
    login_required,
    current_user
)

from flask_wtf.csrf import CSRFProtect, CSRFError
from dotenv import load_dotenv

from database import init_db

from auth import (
    init_auth,
    login_employee,
    logout_employee,
    get_user_context,
    role_required
)

from agent import run_agent


# ==========================================
# 1. APPLICATION CONFIGURATION
# ==========================================

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ["FLASK_SECRET_KEY"]

app.config["SESSION_COOKIE_HTTPONLY"] = True

app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

CSRFProtect(app)


# ==========================================
# 2. INITIALIZE DATABASE AND AUTHENTICATION
# ==========================================

init_db()

init_auth(app)


# ==========================================
# 3. LOGIN
# ==========================================

@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:

        return redirect(url_for("dashboard"))

    error = None

    if request.method == "POST":

        email = request.form.get("email", "")

        password = request.form.get("password", "")

        result = login_employee(email, password)

        if result["success"]:

            return redirect(url_for("dashboard"))

        error = result["message"]

    return render_template(
        "login.html",
        error=error
    )


# ==========================================
# 4. DASHBOARD
# ==========================================

@app.route("/dashboard")
@login_required
def dashboard():

    return render_template(
        "dashboard.html",
        user=get_user_context()
    )


# ==========================================
# 5. AI ASSISTANT CHAT API
# ==========================================

@app.route("/api/chat", methods=["POST"])
@login_required
def chat():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "response": "Invalid request body."
        }), 400

    message = data.get("message", "")

    conversation_id = data.get("conversation_id")

    confirmation = data.get("confirmation")


    # Validate message

    if not isinstance(message, str):

        return jsonify({
            "success": False,
            "response": "Message must be text."
        }), 400

    message = message.strip()

    if not message or len(message) > 4000:

        return jsonify({
            "success": False,
            "response": "Enter a valid message."
        }), 400


    # Validate conversation ID

    if conversation_id is not None:

        if (
            not isinstance(conversation_id, str)
            or len(conversation_id) > 100
        ):

            return jsonify({
                "success": False,
                "response": "Invalid conversation ID."
            }), 400


    # Validate confirmation request

    if confirmation is not None:

        if (
            not isinstance(confirmation, dict)
            or confirmation.get("decision")
            not in ("confirm", "cancel")
            or not isinstance(
                confirmation.get("id"), str
            )
            or not confirmation.get("id")
            or not conversation_id
        ):

            return jsonify({
                "success": False,
                "response": "Invalid confirmation request."
            }), 400


    # Execute AI Agent

    try:

        result = run_agent(

            message=message,

            user=current_user._get_current_object(),

            conversation_id=conversation_id,

            confirmation=confirmation

        )

        return jsonify({
            "success": True,
            **result
        }), 200


    except PermissionError:

        return jsonify({
            "success": False,
            "response": (
                "Access denied or conversation expired. "
                "Please start a new conversation."
            )
        }), 403


    except ValueError as error:

        return jsonify({
            "success": False,
            "response": str(error)
        }), 400


    except Exception:

        app.logger.exception("AI Assistant execution failed")

        return jsonify({
            "success": False,
            "response": (
                "AI Assistant is temporarily unavailable. "
                "Please try again."
            )
        }), 500


# ==========================================
# 6. CURRENT USER PROFILE API
# ==========================================

@app.route("/api/me", methods=["GET"])
@login_required
def get_profile():

    return jsonify(get_user_context())


# ==========================================
# 7. ROLE-BASED TEST APIs
# ==========================================

@app.route("/api/manager")
@role_required("manager")
def manager_api():

    return jsonify({
        "success": True,
        "message": "Manager access granted"
    })


@app.route("/api/hr")
@role_required("hr")
def hr_api():

    return jsonify({
        "success": True,
        "message": "HR access granted"
    })


@app.route("/api/admin")
@role_required("admin")
def admin_api():

    return jsonify({
        "success": True,
        "message": "Admin access granted"
    })


# ==========================================
# 8. LOGOUT
# ==========================================

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_employee()

    return redirect(url_for("login"))


# ==========================================
# 9. CSRF ERROR HANDLING
# ==========================================

@app.errorhandler(CSRFError)
def handle_csrf_error(error):

    if request.path.startswith("/api/"):

        return jsonify({
            "success": False,
            "response": (
                "Security token expired. "
                "Please refresh the page."
            )
        }), 400

    return redirect(url_for("login"))


# ==========================================
# 10. RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        use_reloader=False
    )

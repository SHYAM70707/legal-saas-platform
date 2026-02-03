from flask import Blueprint, render_template

company_bp = Blueprint("company", __name__)

@company_bp.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")

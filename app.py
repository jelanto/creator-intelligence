"""Creator Intelligence - Flask web application."""
import json
import secrets
from datetime import datetime, timezone
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)

from config import Config
from ci import charts
from ci.auth import AuthError, issue_otp, iso, now, verify_otp
from ci.metrics import kappa_strength
from ci.pipeline import AnalysisError, run_analysis
from ci.storage import make_storage
from ci import mailer


def create_app(config_overrides=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)
    app.storage = make_storage(app.config, app.instance_path)
    if mailer.is_configured(app.config):
        print(f"[MAIL] OTP emails will be sent with the Gmail API as {mailer.clean(app.config['GMAIL_SENDER'])}", flush=True)
    else:
        missing = [k for k, v in mailer.settings(app.config).items() if not v]
        print(f"[MAIL] Gmail not configured (missing: {', '.join(missing)}). Codes are printed in the log.", flush=True)

    # ------------------------------------------------------------------ helpers
    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "email" not in session:
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped

    @app.before_request
    def load_user_and_csrf():
        g.user = app.storage.get_user(session["email"]) if "email" in session else None
        if "email" in session and g.user is None:
            session.clear()
        session.setdefault("csrf", secrets.token_hex(16))
        if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
            abort(400, "Your session expired. Please reload the page and try again.")

    @app.context_processor
    def inject():
        return {"csrf_token": session.get("csrf", ""), "user": g.get("user")}

    @app.template_filter("num")
    def num(value):
        try:
            return f"{int(float(value)):,}"
        except (TypeError, ValueError):
            return "—"

    @app.template_filter("pct")
    def pct(value, digits=1):
        try:
            return f"{float(value):.{digits}f}%"
        except (TypeError, ValueError):
            return "—"

    @app.template_filter("date")
    def date(value):
        try:
            return datetime.fromisoformat(str(value)).strftime("%d %b %Y")
        except ValueError:
            return value or "—"

    def start_session(email):
        session.clear()
        session["email"] = email
        session["csrf"] = secrets.token_hex(16)
        app.storage.update("USERS", "email", email, {"last_login": iso(now())})

    # ------------------------------------------------------------------ auth
    @app.route("/")
    def index():
        return redirect(url_for("dashboard" if "email" in session else "login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            if not name or "@" not in email:
                flash("Please enter your name and a valid email address.", "error")
            elif app.storage.get_user(email):
                flash("An account with this email already exists. Please sign in.", "info")
                return redirect(url_for("login", email=email))
            else:
                try:
                    issue_otp(app.storage, app.config, email, "register")
                except AuthError as err:
                    flash(str(err), "error")
                else:
                    session["pending"] = {"email": email, "name": name, "purpose": "register"}
                    return redirect(url_for("verify"))
        return render_template("auth/register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            if not app.storage.get_user(email):
                flash("No account found with this email. Please register first.", "error")
            else:
                try:
                    issue_otp(app.storage, app.config, email, "login")
                except AuthError as err:
                    flash(str(err), "error")
                else:
                    session["pending"] = {"email": email, "purpose": "login"}
                    return redirect(url_for("verify"))
        return render_template("auth/login.html", email=request.args.get("email", ""))

    @app.route("/verify", methods=["GET", "POST"])
    def verify():
        pending = session.get("pending")
        if not pending:
            return redirect(url_for("login"))
        if request.method == "POST":
            try:
                verify_otp(app.storage, app.config, pending["email"], pending["purpose"], request.form.get("otp", ""))
            except AuthError as err:
                flash(str(err), "error")
            else:
                if pending["purpose"] == "register":
                    app.storage.append("USERS", {
                        "user_id": secrets.token_hex(6), "full_name": pending["name"],
                        "email": pending["email"], "created_at": iso(now()), "last_login": iso(now()),
                    })
                start_session(pending["email"])
                flash("Signed in successfully.", "success")
                return redirect(url_for("dashboard"))
        return render_template("auth/verify.html", email=pending["email"],
                               minutes=app.config["OTP_TTL_MINUTES"])

    @app.route("/resend", methods=["POST"])
    def resend():
        pending = session.get("pending")
        if not pending:
            return redirect(url_for("login"))
        try:
            issue_otp(app.storage, app.config, pending["email"], pending["purpose"])
            flash("A new code has been sent.", "success")
        except AuthError as err:
            flash(str(err), "error")
        return redirect(url_for("verify"))

    @app.route("/logout")
    def logout():
        session.clear()
        flash("You have been signed out.", "info")
        return redirect(url_for("login"))

    # ------------------------------------------------------------------ app pages
    @app.route("/dashboard")
    @login_required
    def dashboard():
        hist = app.storage.history(session["email"])
        stats = {"total": len(hist), "comments": 0, "avg_pos": None, "avg_kappa": None, "kappa_label": ""}
        if hist:
            stats["comments"] = sum(int(h["n"] or 0) for h in hist)
            stats["avg_pos"] = sum(float(h["pos_pct"]) for h in hist) / len(hist)
            stats["avg_kappa"] = sum(float(h["kappa"]) for h in hist) / len(hist)
            stats["kappa_label"] = kappa_strength(stats["avg_kappa"])
        trend = charts.trend_line(list(reversed(hist[:10])))
        return render_template("dashboard.html", stats=stats, recent=hist[:5], trend=trend, active="dashboard")

    @app.route("/analyze", methods=["GET", "POST"])
    @login_required
    def analyze():
        url = ""
        if request.method == "POST":
            url = request.form.get("url", "").strip()
            try:
                record = run_analysis(app.config, url, session["email"])
            except AnalysisError as err:
                flash(str(err), "error")
            except Exception:  # noqa: BLE001 - never show a stack trace to users
                app.logger.exception("Analysis failed")
                flash("Something went wrong while analysing this video. Please try again.", "error")
            else:
                app.storage.append("ANALYSIS_HISTORY", record)
                return redirect(url_for("results", analysis_id=record["analysis_id"]))
        return render_template("analyze.html", url=url, max_comments=app.config["MAX_COMMENTS"], active="analyze")

    @app.route("/results/<analysis_id>")
    @login_required
    def results(analysis_id):
        a = app.storage.get_analysis(session["email"], analysis_id)
        if not a:
            abort(404)
        s = {k: float(a[k]) for k in ("pos_pct", "neu_pct", "neg_pct", "tb_pos_pct", "tb_neu_pct", "tb_neg_pct")}
        s["n"] = int(a["n"])
        words = json.loads(a["top_words"]) if a.get("top_words") else []
        imgs = {
            "donut": charts.distribution_donut(s),
            "bars": charts.comparison_bars(s),
            "cloud": charts.word_cloud(words),
        }
        marker = max(2, min(98, (float(a["nss"]) + 100) / 2))   # NSS -100..100 -> 0..100 % along the bar
        return render_template("results.html", a=a, imgs=imgs, words=words[:12], marker=marker, active="analyze")

    @app.route("/history")
    @login_required
    def history():
        q = request.args.get("q", "").strip().lower()
        rows = app.storage.history(session["email"])
        if q:
            rows = [r for r in rows if q in r["video_title"].lower() or q in r["channel"].lower()]
        return render_template("history.html", rows=rows, q=q, active="history")

    @app.route("/profile")
    @login_required
    def profile():
        hist = app.storage.history(session["email"])
        return render_template("profile.html", count=len(hist), active="profile")

    @app.errorhandler(404)
    def not_found(_):
        return render_template("error.html", code=404, message="We couldn't find that page."), 404

    @app.errorhandler(400)
    def bad_request(err):
        return render_template("error.html", code=400, message=getattr(err, "description", "Bad request.")), 400

    @app.context_processor
    def year():
        return {"year": datetime.now(timezone.utc).year}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)

import logging
import sqlite3

from flask import Flask, abort, jsonify, redirect, render_template, request

import config
import database
from modules.click_analytics import record_opted_in_click
from modules.link_generator import get_link, is_link_active
from modules.location_sharing import (
    UpdateRateLimitError,
    get_session,
    grant_consent,
    purge_location_records,
    stop_session,
    update_location,
)
from modules.screen_sharing import (
    enqueue_signal,
    expire_screen_sessions,
    get_share_session,
    get_viewer_session,
    pending_screenshot_requests,
    poll_signals,
    request_screenshot,
    respond_to_screenshot,
    save_approved_screenshot,
    screenshot_request_status,
    start_screen_sharing,
    stop_screen_session,
)


app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=6 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=True,
)
database.initialize()
purge_location_records()
expire_screen_sessions()
logging.getLogger("werkzeug").setLevel(logging.ERROR)


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(self), display-capture=(self)"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; script-src 'self'; "
        "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'self'"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def home():
    return render_template("dashboard.html")


@app.get("/health")
def health():
    try:
        with database.connect() as db:
            db.execute("SELECT 1").fetchone()
    except sqlite3.Error:
        app.logger.exception("Database health check failed.")
        return jsonify(status="unhealthy", database="unavailable"), 503
    return jsonify(status="ok", database="ok")


@app.get("/s/<token>")
def share_link(token):
    link = get_link(token)
    if not is_link_active(link):
        abort(404)
    return render_template("disclosure.html", link=link)


@app.post("/s/<token>/continue")
def continue_link(token):
    link = get_link(token)
    if not is_link_active(link):
        abort(404)
    if request.form.get("analytics_consent") == "yes":
        record_opted_in_click(link["id"])
    return redirect(link["destination"], code=302)


@app.get("/location/<token>")
def location_page(token):
    session = get_session(token)
    if not session:
        abort(404)
    return render_template("location.html", session=session)


@app.post("/location/<token>/continue")
def location_continue(token):
    session = get_session(token)
    if not session or not session["destination"]:
        abort(404)
    if session["status"] in ("pending", "sharing"):
        stop_session(token)
    return redirect(session["destination"], code=302)


@app.post("/api/location/<token>/consent")
def location_consent(token):
    if not request.is_json:
        return jsonify(error="JSON request required."), 415
    try:
        grant_consent(token)
    except ValueError as exc:
        return jsonify(error=str(exc)), 410
    return jsonify(ok=True)


@app.post("/api/location/<token>/update")
def location_update(token):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="JSON object required."), 400
    session = get_session(token)
    if not session or session["status"] != "sharing":
        return jsonify(error="Location sharing has not been authorized or has ended."), 410
    try:
        update_location(
            token,
            payload.get("latitude"),
            payload.get("longitude"),
            payload.get("accuracy"),
        )
    except UpdateRateLimitError as exc:
        return jsonify(error=str(exc)), 429
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    return jsonify(ok=True)


@app.get("/api/location/<token>/latest")
def location_latest(token):
    session = get_session(token)
    if not session:
        abort(404)
    return jsonify(
        status=session["status"],
        latitude=session["latitude"],
        longitude=session["longitude"],
        accuracy=session["accuracy"],
        updated_at=session["updated_at"],
    )


@app.post("/api/location/<token>/stop")
def location_stop(token):
    if not request.is_json:
        return jsonify(error="JSON request required."), 415
    try:
        stop_session(token)
    except ValueError:
        abort(404)
    return jsonify(ok=True)


@app.get("/screen/<token>")
def screen_share_page(token):
    session = get_share_session(token)
    if not session:
        abort(404)
    return render_template(
        "screen_share.html", token=token, session=session, stun_url=config.SCREEN_STUN_URL
    )


@app.get("/screen/view/<token>")
def screen_viewer_page(token):
    session = get_viewer_session(token)
    if not session:
        abort(404)
    return render_template(
        "screen_viewer.html", token=token, session=session, stun_url=config.SCREEN_STUN_URL
    )


def _screen_role(role, expected):
    if role != expected:
        abort(404)


@app.post("/api/screen/<token>/<role>/start")
def screen_start(token, role):
    _screen_role(role, "share")
    if not request.is_json:
        return jsonify(error="JSON request required."), 415
    try:
        start_screen_sharing(token)
    except ValueError as exc:
        return jsonify(error=str(exc)), 410
    return jsonify(ok=True)


@app.get("/api/screen/<token>/<role>/signals")
def screen_signals(token, role):
    if role not in ("share", "viewer"):
        abort(404)
    try:
        cursor = int(request.args.get("after", "0"))
        signals = poll_signals(token, role, cursor)
    except (ValueError, TypeError) as exc:
        return jsonify(error=str(exc)), 410
    return jsonify(signals=signals)


@app.post("/api/screen/<token>/<role>/signals")
def screen_send_signal(token, role):
    if role not in ("share", "viewer"):
        abort(404)
    if not request.is_json:
        return jsonify(error="JSON request required."), 415
    payload = request.get_json()
    try:
        enqueue_signal(token, role, payload.get("kind"), payload.get("payload"))
    except (AttributeError, ValueError) as exc:
        return jsonify(error=str(exc)), 400 if isinstance(exc, AttributeError) else 410
    return jsonify(ok=True)


@app.post("/api/screen/<token>/<role>/stop")
def screen_stop(token, role):
    if role not in ("share", "viewer"):
        abort(404)
    if not request.is_json:
        return jsonify(error="JSON request required."), 415
    try:
        stop_screen_session(token, role)
    except ValueError as exc:
        return jsonify(error=str(exc)), 410
    return jsonify(ok=True)


@app.post("/api/screen/<token>/viewer/screenshot-requests")
def screen_request_screenshot(token):
    if not request.is_json:
        return jsonify(error="JSON request required."), 415
    try:
        request_id = request_screenshot(token)
    except ValueError as exc:
        return jsonify(error=str(exc)), 410
    return jsonify(request_id=request_id)


@app.get("/api/screen/<token>/viewer/screenshot-requests/<int:request_id>")
def screen_screenshot_status(token, request_id):
    try:
        result = screenshot_request_status(token, request_id)
    except ValueError as exc:
        return jsonify(error=str(exc)), 410
    return jsonify(result)


@app.get("/api/screen/<token>/share/screenshot-requests")
def screen_pending_screenshot_requests(token):
    try:
        requests = pending_screenshot_requests(token)
    except ValueError as exc:
        return jsonify(error=str(exc)), 410
    return jsonify(requests=requests)


@app.post("/api/screen/<token>/share/screenshot-requests/<int:request_id>")
def screen_screenshot_decision(token, request_id):
    if not request.is_json:
        return jsonify(error="JSON request required."), 415
    try:
        respond_to_screenshot(token, request_id, request.get_json().get("approved"))
    except (AttributeError, ValueError) as exc:
        return jsonify(error=str(exc)), 400 if isinstance(exc, AttributeError) else 410
    return jsonify(ok=True)


@app.post("/api/screen/<token>/share/screenshots/<int:request_id>")
def screen_screenshot_upload(token, request_id):
    if request.mimetype != "image/png":
        return jsonify(error="PNG image required."), 415
    try:
        path = save_approved_screenshot(token, request_id, request.get_data(cache=False))
    except ValueError as exc:
        return jsonify(error=str(exc)), 410
    return jsonify(ok=True, filename=path.name)


def run():
    if config.HOST not in ("127.0.0.1", "localhost", "::1"):
        raise RuntimeError(
            "The built-in server is local-only. Configure a production WSGI server "
            "and HTTPS reverse proxy before exposing this app."
        )
    database.initialize()
    app.run(host=config.HOST, port=config.PORT, debug=False)


if __name__ == "__main__":
    run()

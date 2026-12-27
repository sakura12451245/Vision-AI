import hmac
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, request, send_file

from ai import AIError, ask

load_dotenv()
app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
BASE = Path(__file__).resolve().parent


@app.get("/")
def index():
    return send_file(BASE / "index.html")


@app.get("/<name>")
def asset(name):
    if name not in ("style.css", "app.js"):  # остальные файлы закрыты
        abort(404)
    return send_file(BASE / name)


@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    password = os.getenv("APP_PASSWORD", "")
    if not password or not hmac.compare_digest(str(data.get("password", "")).encode(), password.encode()):
        return jsonify(error="Неверный пароль. Проверь его в настройках."), 401
    messages, image = data.get("messages"), data.get("image")
    valid = (isinstance(messages, list) and 0 < len(messages) <= 20 and all(
        isinstance(m, dict) and m.get("role") in ("user", "ai")
        and isinstance(m.get("text"), str) and 0 < len(m["text"]) <= 20000 for m in messages))
    if not valid or (image and not (isinstance(image, str) and image.startswith("/9j/"))):
        return jsonify(error="Неверный запрос или слишком длинное сообщение."), 400
    try:
        return jsonify(text=ask(messages, image))
    except AIError as error:
        return jsonify(error=str(error)), 502

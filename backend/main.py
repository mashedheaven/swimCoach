import os
import secrets
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(PROJECT_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from flask import Flask  # noqa: E402
from flask_cors import CORS  # noqa: E402

from api.devices import devices_bp  # noqa: E402
from api.endpoints import api_bp  # noqa: E402
from config import STATIC_DIR  # noqa: E402
from db.database import init_db  # noqa: E402


def _secret_key() -> str:
    """Signing key for auth tokens: env var, else a key persisted next to the DB."""
    if os.environ.get("SWIMSENSEI_SECRET"):
        return os.environ["SWIMSENSEI_SECRET"]
    key_file = BACKEND_DIR / ".secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
    return key_file.read_text().strip()


def create_app() -> Flask:
    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    app.config["SECRET_KEY"] = _secret_key()
    app.config["MAX_CONTENT_LENGTH"] = 300 * 1024 * 1024  # 300 MB uploads (matches the UI)
    CORS(app, origins=["http://localhost:5173", "http://127.0.0.1:5173"], supports_credentials=True)
    init_db()
    app.register_blueprint(api_bp)
    app.register_blueprint(devices_bp)

    @app.route("/test")
    def test():
        return "Hello SwimSensei!"

    return app


app = create_app()

if __name__ == "__main__":
    # Warm up models in the background so the first analysis is fast
    if os.environ.get("SWIMSENSEI_PRELOAD", "1") == "1":
        import threading

        def _warm():
            from services.swimcoach import get_coach
            get_coach()
        threading.Thread(target=_warm, daemon=True).start()
    app.run(debug=False, use_reloader=False, host="0.0.0.0", port=int(os.environ.get("PORT", 5001)), threaded=True)

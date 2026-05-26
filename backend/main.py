from flask import Flask
from api.endpoints import api_bp
from flask_cors import CORS
import os
from db.database import init_db

app = Flask(__name__, static_folder=os.path.join(os.path.dirname(__file__), '..', 'static'))
app.config["UPLOAD_FOLDER"] = "uploads"
app.config["VIDEO_FOLDER"] = "videos"
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["VIDEO_FOLDER"], exist_ok=True)
CORS(app, origins="http://localhost:5173", supports_credentials=True)
# Allow both localhost and 127.0.0.1
# Initialize DB tables
init_db()

# Register endpoints Blueprint
app.register_blueprint(api_bp)

# Then add any test or additional routes
@app.route("/test")
def test():
    return "Hello SwimSensei123!"

if __name__ == "__main__":
    app.run(debug=False, use_reloader=False, host="0.0.0.0", port=5001)



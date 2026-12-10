import os
from flask import Flask, jsonify

APP_ENV = os.environ.get("APP_ENV", "development")

app = Flask(__name__)


@app.route("/")
def index():
    return app.send_static_file("index.html")


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "env": APP_ENV})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)

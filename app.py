
from flask import Flask, request, jsonify
from PIL import Image
import pytesseract
import re
import os

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

@app.route("/", methods=["GET"])
def home():
    return "Swift Image Editor is running!"

@app.route("/detect", methods=["POST"])
def detect():
    if "image" not in request.files:
        return jsonify({"error": "Please upload an image"}), 400

    file = request.files["image"]

    try:
        image = Image.open(io.BytesIO(file.read()))
        text = pytesseract.image_to_string(image)

        pattern = (
            r"\b\d{4}[-/]\d{2}[-/]\d{2}"
            r"\s+\d{2}:\d{2}:\d{2}\b"
        )

        dates = re.findall(pattern, text)

        return jsonify({
            "success": True,
            "detected_dates": dates,
            "message": "Image scanned successfully"
        })

    except Exception:
        return jsonify({"error": "Could not process this image"}), 400

if __name__ == "__main__":
        app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
  

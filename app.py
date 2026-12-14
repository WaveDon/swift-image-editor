
from flask import Flask, request, jsonify, render_template_string
from PIL import Image
import pytesseract
import re
import os
import io

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Swift Image Editor</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 500px;
            margin: 50px auto;
            padding: 20px;
            text-align: center;
            background: #f5f5f5;
        }
        .box {
            background: white;
            padding: 25px;
            border-radius: 12px;
        }
        button {
            padding: 12px 20px;
            background: #246bfe;
            color: white;
            border: 0;
            border-radius: 6px;
            margin-top: 15px;
        }
    </style>
</head>
<body>
    <div class="box">
        <h2>Swift Image Editor</h2>
        <p>Upload an image to detect its date and time.</p>
        <form action="/detect" method="POST"
              enctype="multipart/form-data">
            <input type="file" name="image"
                   accept="image/*" required>
            <br>
            <button type="submit">Scan Image</button>
        </form>
    </div>
</body>
</html>
"""

@app.route("/", methods=["GET"])
def home():
    return PAGE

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

        return render_template_string("""
            <h2>Scan Results</h2>
            {% if dates %}
                <p>Detected date and time:</p>
                {% for date in dates %}
                    <p><strong>{{ date }}</strong></p>
                {% endfor %}
            {% else %}
                <p>No matching date and time found.</p>
            {% endif %}
            <a href="/">Scan another image</a>
        """, dates=dates)

    except Exception:
        return jsonify({"error": "Could not process this image"}), 400

if __name__ == "__main__":
    app.run(host="0.0.0.0",
            port=int(os.environ.get("PORT", 10000)))

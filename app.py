
from flask import Flask, request, jsonify, render_template_string
from PIL import Image
import pytesseract
import dateparser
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
            max-width: 550px;
            margin: 40px auto;
            padding: 20px;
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
        .result {
            background: #f0f4ff;
            padding: 12px;
            margin: 12px 0;
            border-radius: 8px;
            overflow-wrap: anywhere;
        }
    </style>
</head>
<body>
<div class="box">
    <h2>Swift Image Editor</h2>
    <p>Upload an image to detect date and time.</p>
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


RESULT_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Swift Scan Results</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 550px;
            margin: 40px auto;
            padding: 20px;
            background: #f5f5f5;
        }
        .box {
            background: white;
            padding: 25px;
            border-radius: 12px;
        }
        .result {
            background: #f0f4ff;
            padding: 12px;
            margin: 12px 0;
            border-radius: 8px;
            overflow-wrap: anywhere;
        }
        pre {
            background: #f5f5f5;
            padding: 12px;
            border-radius: 8px;
            white-space: pre-wrap;
            overflow-wrap: anywhere;
        }
        a { color: #246bfe; }
    </style>
</head>
<body>
<div class="box">
    <h2>Scan Results</h2>

    {% if results %}
        <p>Possible date and time matches:</p>

        {% for item in results %}
            <div class="result">
                <p><strong>Original text:</strong></p>
                <p>{{ item.original }}</p>

                {% if item.ambiguous %}
                    <p><strong>Interpretation:</strong>
                    Ambiguous date format. Please confirm.</p>
                {% else %}
                    <p><strong>Interpreted date/time:</strong></p>
                    <p>{{ item.parsed }}</p>
                {% endif %}
            </div>
        {% endfor %}
    {% else %}
        <p>No confident date and time match found.</p>
    {% endif %}

    <h3>Raw text detected by Swift:</h3>
    <pre>{{ raw_text }}</pre>

    <a href="/">Scan another image</a>
</div>
</body>
</html>
"""


DATE_PATTERN = re.compile(
    r"\b(?:"
    r"\d{4}[-/]\d{1,2}[-/]\d{1,2}"
    r"|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}"
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
    r"[a-z]*\s+\d{1,2}"
    r")\b",
    re.IGNORECASE
)

TIME_PATTERN = re.compile(
    r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM)?\b",
    re.IGNORECASE
)

def detect_dates(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    results = []
    seen = set()

    settings = {
        "STRICT_PARSING": False,
        "PREFER_LOCALE_DATE_ORDER": True
    }

    # Check individual lines and neighbouring lines
    candidates = list(lines)

    for i in range(len(lines) - 1):
        candidates.append(lines[i] + " " + lines[i + 1])

    for original in candidates:
        if not DATE_PATTERN.search(original):
            continue

        if not TIME_PATTERN.search(original):
            continue

        parsed_dmy = dateparser.parse(
            original,
            settings={**settings, "DATE_ORDER": "DMY"}
        )

        parsed_mdy = dateparser.parse(
            original,
            settings={**settings, "DATE_ORDER": "MDY"}
        )

        if not parsed_dmy and not parsed_mdy:
            continue

        ambiguous = (
            parsed_dmy is not None
            and parsed_mdy is not None
            and parsed_dmy != parsed_mdy
        )

        parsed = parsed_dmy or parsed_mdy

        key = original.lower()

        if key in seen:
            continue

        seen.add(key)

        results.append({
            "original": original,
            "parsed": parsed.strftime("%Y-%m-%d %H:%M:%S"),
            "ambiguous": ambiguous
        })

    return results


@app.route("/", methods=["GET"])
def home():
    return PAGE


@app.route("/detect", methods=["POST"])
def detect():
    if "image" not in request.files:
        return jsonify({"error": "Please upload an image"}), 400

    file = request.files["image"]

    if not file.filename:
        return jsonify({"error": "Please select an image"}), 400

    try:
        image = Image.open(io.BytesIO(file.read()))
        image.load()

        text = pytesseract.image_to_string(image)
        results = detect_dates(text)

        return render_template_string(
    RESULT_PAGE,
    results=results,
    raw_text=text
        )

    except Exception:
        return jsonify({
            "error": "Could not process this image"
        }), 400


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
)
            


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

    date_pattern = re.compile(
        r"\b(?:"
        r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}"
        r"|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}"
        r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
        r"[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?"
        r"(?:,?\s+\d{2,4})?"
        r"|\d{1,2}(?:st|nd|rd|th)?\s+"
        r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
        r"[a-z]*(?:,?\s+\d{2,4})?"
        r")\b",
        re.IGNORECASE
    )

    time_pattern = re.compile(
        r"(?<!\d)(?:"
        r"(?:[01]?\d|2[0-3]):[0-5]\d"
        r"(?::[0-5]\d)?(?:\s*[AP]\.?M\.?)?"
        r"|(?:1[0-2]|0?[1-9])\s*[AP]\.?M\.?"
        r")(?!\w)",
        re.IGNORECASE
    )

    settings = {
        "STRICT_PARSING": False,
        "PREFER_LOCALE_DATE_ORDER": True
    }

    candidates = list(lines)

    for i in range(len(lines)):
        for j in range(i + 1, min(i + 3, len(lines))):
            candidates.append(" ".join(lines[i:j + 1]))

    for original in candidates:
        date_matches = list(date_pattern.finditer(original))
        time_matches = list(time_pattern.finditer(original))

        if not date_matches or not time_matches:
            continue

        for date_match in date_matches:
            for time_match in time_matches:
                date_text = date_match.group()
                time_text = time_match.group()

                combined = date_text + " " + time_text

                parsed_values = []

                for order in ("DMY", "MDY", "YMD"):
                    parsed = dateparser.parse(
                        combined,
                        settings={
                            **settings,
                            "DATE_ORDER": order
                        }
                    )

                    if parsed is not None:
                        parsed_values.append(parsed)

                if not parsed_values:
                    continue

                unique_values = list(dict.fromkeys(parsed_values))
                ambiguous = len(unique_values) > 1
                parsed = unique_values[0]

                key = (
                    date_text.lower(),
                    time_text.lower(),
                    parsed.strftime("%Y-%m-%d %H:%M:%S")
                )

                if key in seen:
                    continue

                seen.add(key)

                results.append({
                    "original": combined,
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
            

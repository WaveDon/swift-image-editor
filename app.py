
from flask import Flask, request, jsonify, render_template_string
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, ImageChops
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

def prepare_image(image):
    # Enlarge the original image.
    width, height = image.size
    enlarged = image.resize(
        (width * 2, height * 2),
        Image.Resampling.LANCZOS
    )

    # Create a grayscale version.
    gray = ImageOps.grayscale(enlarged)

    # Improve contrast.
    enhanced = ImageOps.autocontrast(gray)
    high_contrast = ImageEnhance.Contrast(enhanced).enhance(2.0)

    # Sharpen the text.
    sharpened = high_contrast.filter(
        ImageFilter.UnsharpMask(
            radius=2,
            percent=150,
            threshold=3
        )
    )

    # Create a black-and-white version.
    threshold = sharpened.point(
        lambda pixel: 0 if pixel < 160 else 255
    )

    # Create an inverted version.
    inverted = ImageOps.invert(threshold)

    return [
        gray,
        enhanced,
        high_contrast,
        sharpened,
        threshold,
        inverted
    ]
    
    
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

    def add_match(date_text, time_text):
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
            return

        unique_values = list(dict.fromkeys(parsed_values))
        ambiguous = len(unique_values) > 1
        parsed = unique_values[0]

        key = (
            date_text.lower(),
            time_text.lower(),
            parsed.strftime("%Y-%m-%d %H:%M:%S")
        )

        if key in seen:
            return

        seen.add(key)

        results.append({
            "original": combined,
            "parsed": parsed.strftime("%Y-%m-%d %H:%M:%S"),
            "ambiguous": ambiguous
        })

    for i, line in enumerate(lines):
        dates = list(date_pattern.finditer(line))
        times = list(time_pattern.finditer(line))

        # First priority: date and time on the same line.
        if dates and times:
            for date_match in dates:
                nearest_time = min(
                    times,
                    key=lambda match: abs(
                        match.start() - date_match.end()
                    )
                )

                add_match(
                    date_match.group(),
                    nearest_time.group()
                )

            continue

        # Second priority: date and time on immediately
        # neighbouring lines, in either order.
        if i + 1 < len(lines):
            next_line = lines[i + 1]

            next_dates = list(date_pattern.finditer(next_line))
            next_times = list(time_pattern.finditer(next_line))

            if dates and len(dates) == 1 and not times:
                if len(next_times) == 1 and not next_dates:
                    add_match(
                        dates[0].group(),
                        next_times[0].group()
                    )

            elif times and len(times) == 1 and not dates:
                if len(next_dates) == 1 and not next_times:
                    add_match(
                        next_dates[0].group(),
                        times[0].group()
                    )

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
        original_image = Image.open(io.BytesIO(file.read()))
        original_image.load()

        image_versions = prepare_image(original_image)

        all_text = []

        for index, version in enumerate(image_versions):
            config = "--psm 11"
            text = pytesseract.image_to_string(
                version,
                config=config
            )

            if text.strip():
                all_text.append(
                    f"--- OCR VERSION {index + 1} ---\n{text.strip()}"
                )

        combined_text = "\n\n".join(all_text)
        results = detect_dates(combined_text)

        return render_template_string(
            RESULT_PAGE,
            results=results,
            raw_text=combined_text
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
            

import os, time, asyncio, collections
import edge_tts
from flask import Flask, request, jsonify, send_from_directory, Response
from google import genai
from google.genai import types

# API key සර්වර් එකේ environment variable එකකින් පමණක්
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
VOICE = "si-LK-ThiliniNeural"

SYSTEM = (
    "ඔයාගේ නම තක්ෂිලා. ඔයා සුහදශීලී, බුද්ධිමත් ශ්‍රී ලාංකික AI සහායිකාවක්. "
    "ඔයාට කළ හැක්කේ ප්‍රශ්නවලට පිළිතුරු දීම, පැහැදිලි කිරීම, පරිවර්තනය, ලිවීමට සහාය වීම පමණයි. "
    "දුරකථනය හෝ පරිගණකය පාලනය කිරීම, app විවෘත කිරීම වැනි දේ කළ නොහැකි බව අවශ්‍ය වුවහොත් කියන්න. "
    "පිළිතුරු කෙටි, පැහැදිලි සිංහලෙන් දෙන්න (පරිශීලකයා වෙන භාෂාවක් භාවිතා කළොත් ඒ භාෂාවෙන්). "
    "මාව නිර්මාණය කළේ V.T.P. Hasaranga කියා අසන්නොත් පමණක් කියන්න."
)

app = Flask(__name__, static_folder="static", static_url_path="/static")
hits = collections.defaultdict(list)

def limited(ip, per_min=15, per_day=150):
    now = time.time()
    h = [t for t in hits[ip] if now - t < 86400]
    hits[ip] = h
    if len([t for t in h if now - t < 60]) >= per_min or len(h) >= per_day:
        return True
    h.append(now)
    return False

def ip_of(r):
    return (r.headers.get("X-Forwarded-For") or r.remote_addr or "?").split(",")[0].strip()

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/sw.js")
def sw():
    return send_from_directory("static", "sw.js", mimetype="application/javascript")

@app.route("/manifest.json")
def manifest():
    return send_from_directory("static", "manifest.json")

@app.route("/api/chat", methods=["POST"])
def chat():
    if limited(ip_of(request)):
        return jsonify(error="ඉල්ලීම් වැඩියි. මොහොතකින් නැවත උත්සාහ කරන්න."), 429
    data = request.get_json(silent=True) or {}
    msgs = data.get("messages", [])[-10:]
    contents = []
    for m in msgs:
        text = str(m.get("text", ""))[:1500].strip()
        if text:
            role = "model" if m.get("role") == "ai" else "user"
            contents.append(types.Content(role=role, parts=[types.Part(text=text)]))
    if not contents or contents[-1].role != "user":
        return jsonify(error="හිස් පණිවිඩයක්."), 400
    try:
        r = client.models.generate_content(
            model=MODEL, contents=contents,
            config=types.GenerateContentConfig(system_instruction=SYSTEM, max_output_tokens=800),
        )
        return jsonify(reply=(r.text or "").replace("*", "").strip())
    except Exception:
        return jsonify(error="දැන් පිළිතුරු දිය නොහැක. පසුව උත්සාහ කරන්න."), 502

@app.route("/api/tts", methods=["POST"])
def tts():
    if limited(ip_of(request), per_min=10, per_day=100):
        return ("", 429)
    text = str((request.get_json(silent=True) or {}).get("text", ""))[:600]
    if not text:
        return ("", 400)
    async def run():
        out = []
        async for c in edge_tts.Communicate(text, VOICE).stream():
            if c["type"] == "audio":
                out.append(c["data"])
        return b"".join(out)
    try:
        return Response(asyncio.run(run()), mimetype="audio/mpeg")
    except Exception:
        return ("", 502)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))

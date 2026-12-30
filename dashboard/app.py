import os
import json
import asyncio
import cbor2
import aiocoap
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

# Chemins vers les fichiers générés à la racine du projet
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_FILE = os.path.join(BASE_DIR, "agro_data.json")
STATE_FILE = os.path.join(BASE_DIR, "pump_state.json")
COAP_PUMP_URI = "coap://127.0.0.1:5683/pompe/etat"

async def coap_set_pump(etat):
    ctx = await aiocoap.Context.create_client_context()
    payload = cbor2.dumps({"etat": etat})
    req = aiocoap.Message(code=aiocoap.PUT, uri=COAP_PUMP_URI, payload=payload)
    resp = await asyncio.wait_for(ctx.request(req).response, timeout=2.0)
    return cbor2.loads(resp.payload)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/data")
def get_data():
    data = {"measurements": [], "events": []}
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                data = json.load(f)
        except Exception:
            pass

    pump_on = False
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                pump_on = json.load(f).get("pump_on", False)
        except Exception:
            pass

    data["pump_on"] = pump_on
    return jsonify(data)

@app.route("/api/pump", methods=["POST"])
def toggle_pump():
    body = request.get_json()
    target_state = body.get("etat", "OFF").upper()
    try:
        res = asyncio.run(coap_set_pump(target_state))
        return jsonify({"ok": True, "coap_response": res})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500
@app.route("/favicon.svg")
def favicon():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
        <rect width="32" height="32" rx="8" fill="#1a73e8"/>
        <path d="M16 7c-4.5 4.2-7 7.6-7 11a7 7 0 0 0 14 0c0-3.4-2.5-6.8-7-11z" fill="#ffffff"/>
        <circle cx="13.5" cy="19.5" r="1.5" fill="#1a73e8" opacity="0.35"/>
    </svg>"""
    return svg, 200, {"Content-Type": "image/svg+xml"}
if __name__ == "__main__":
    print("🌍 Dashboard Smart Agro IoT démarré sur http://127.0.0.1:5000")
    app.run(debug=True, port=5000)
import asyncio
import socket
import json
import time
import os
from datetime import datetime
import cbor2
import aiocoap
import paho.mqtt.client as mqtt
from pymongo import MongoClient

# Configuration
UDP_IP = "127.0.0.1"
UDP_PORT = 33033
COAP_PUMP_URI = "coap://127.0.0.1:5683/pompe/etat"
COAP_DISCOVERY_URI = "coap://127.0.0.1:5683/.well-known/core"
MQTT_BROKER = "127.0.0.1"
MQTT_TOPIC = "agro/alertes"

# Seuils d'irrigation automatique (Edge Computing)
SEUIL_SEC = 32.0      # < 32% -> Demarrer s9i
SEUIL_HUMIDE = 55.0   # > 55% -> Arreter s9i

# 1. Annuaire Centralisé (Découverte Dynamique)
annuaire_objets = {}

# 2. Connexion MongoDB (m3a fallback local JSON ila ma kantch MongoDB khddama)
mongo_collection = None
mongo_events = None
try:
    client_db = MongoClient("mongodb://127.0.0.1:27017/", serverSelectionTimeoutMS=1500)
    client_db.server_info()
    db = client_db["smart_agro_db"]
    mongo_collection = db["measurements"]
    mongo_events = db["events"]
    print("✅ Connecté à MongoDB (smart_agro_db)")
except Exception:
    print("⚠️ MongoDB non détectée -> Bascule automatique sur stockage local (agro_data.json)")

# 3. Connexion MQTT Broker (m3a fallback ila ma kanch Mosquitto khddam)
mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
mqtt_connected = False
try:
    mqtt_client.connect(MQTT_BROKER, 1883, 60)
    mqtt_client.loop_start()
    mqtt_connected = True
    print("✅ Connecté au Broker MQTT (127.0.0.1:1883)")
except Exception:
    print("⚠️ Broker MQTT non détecté -> Mode simulation des publications MQTT activé")

def publish_mqtt_alert(alert_type, message):
    payload = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "type": alert_type,
        "message": message
    }
    if mqtt_connected:
        mqtt_client.publish(MQTT_TOPIC, json.dumps(payload))
    print(f"📢 [MQTT Publish -> {MQTT_TOPIC}] {alert_type}: {message}")
    save_event(payload)

def save_measurement(record):
    if mongo_collection is not None:
        mongo_collection.insert_one(record.copy())
    data = {"measurements": [], "events": []}
    if os.path.exists("agro_data.json"):
        try:
            with open("agro_data.json", "r") as f:
                data = json.load(f)
        except Exception:
            pass
    data["measurements"].append(record)
    data["measurements"] = data["measurements"][-100:]
    with open("agro_data.json", "w") as f:
        json.dump(data, f, indent=2)

def save_event(event):
    if mongo_events is not None:
        mongo_events.insert_one(event.copy())
    data = {"measurements": [], "events": []}
    if os.path.exists("agro_data.json"):
        try:
            with open("agro_data.json", "r") as f:
                data = json.load(f)
        except Exception:
            pass
    data["events"].append(event)
    data["events"] = data["events"][-30:]
    with open("agro_data.json", "w") as f:
        json.dump(data, f, indent=2)

async def discover_coap_actuator():
    """Découverte dynamique de l'actionneur via /.well-known/core"""
    try:
        ctx = await aiocoap.Context.create_client_context()
        req = aiocoap.Message(code=aiocoap.GET, uri=COAP_DISCOVERY_URI)
        resp = await asyncio.wait_for(ctx.request(req).response, timeout=2.0)
        links = resp.payload.decode("utf-8")
        annuaire_objets["pompe_irrigation_01"] = {
            "type": "Actionneur (CoAP/ROA)",
            "uri": COAP_PUMP_URI,
            "resources": links,
            "statut": "En ligne"
        }
        print(f"🔍 [Découverte CoAP] Actionneur enregistré dans l'annuaire : {links}")
    except Exception:
        print("⚠️ Actionneur CoAP introuvable (Assurez-vous que actuator_node.py tourne)")

async def get_coap_pump_state():
    """Lit l'état réel de la pompe via CoAP GET (ROA RETRIEVE)"""
    try:
        ctx = await aiocoap.Context.create_client_context()
        req = aiocoap.Message(code=aiocoap.GET, uri=COAP_PUMP_URI)
        resp = await asyncio.wait_for(ctx.request(req).response, timeout=2.0)
        data = cbor2.loads(resp.payload)
        return data.get("etat") == "ON"
    except Exception:
        return False

async def send_coap_pump_command(etat):
    """Envoie une requête CoAP PUT (ROA UPDATE) en CBOR à la pompe"""
    try:
        ctx = await aiocoap.Context.create_client_context()
        payload = cbor2.dumps({"etat": etat})
        req = aiocoap.Message(code=aiocoap.PUT, uri=COAP_PUMP_URI, payload=payload)
        resp = await asyncio.wait_for(ctx.request(req).response, timeout=2.0)
        res_data = cbor2.loads(resp.payload)
        print(f"🎯 [CoAP PUT -> Pompe] Commande '{etat}' confirmée : {res_data}")
        return True
    except Exception as e:
        print(f"❌ Erreur CoAP PUT : {e}")
        return False

def decode_senml_delta(senml_list):
    """Reconstruit les valeurs réelles à partir du format SenML + Delta"""
    base_name = senml_list[0].get("bn", "unknown_device")
    base_time = senml_list[0].get("bt", int(time.time()))
    
    if base_name not in annuaire_objets:
        annuaire_objets[base_name] = {
            "type": "Capteur Multi-grandeurs (SenML/CBOR)",
            "mesures": ["soil_humidity", "temperature"],
            "premiere_vue": datetime.fromtimestamp(base_time).strftime("%H:%M:%S")
        }
        print(f"🆕 [Annuaire Dynamique] Nouvel objet découvert et enregistré : {base_name}")

    reconstructed_humidity = []
    current_val_int = 0
    temp_val = None

    for idx, rec in enumerate(senml_list):
        if rec.get("n") == "temperature":
            temp_val = rec.get("v")
        else:
            val = rec.get("v", 0)
            if idx == 0:
                current_val_int = val
            else:
                current_val_int += val
            reconstructed_humidity.append(round(current_val_int / 100.0, 2))

    return base_name, base_time, reconstructed_humidity, temp_val

async def gateway_loop():
    await discover_coap_actuator()
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((UDP_IP, UDP_PORT))
    sock.setblocking(False)
    loop = asyncio.get_running_loop()

    print(f"\n🌐 IoT Gateway en écoute sur UDP {UDP_IP}:{UDP_PORT}...\n")

    while True:
        cbor_data, addr = await loop.sock_recvfrom(sock, 4096)
        senml_list = cbor2.loads(cbor_data)
        
        device_id, bt, hum_series, temp = decode_senml_delta(senml_list)
        latest_hum = hum_series[-1]
        
        # Vérification de l'état réel de la pompe via CoAP GET
        pump_is_on = await get_coap_pump_state()
        
        print(f"📥 [Paquet CBOR reçu de {device_id}]")
        print(f"   -> Série Humidité reconstruite : {hum_series}% | Temp : {temp}°C | Pompe: {'ON' if pump_is_on else 'OFF'}")

        record = {
            "device_id": device_id,
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "humidity": latest_hum,
            "temperature": temp,
            "pump_on": pump_is_on
        }
        save_measurement(record)

        # Décision Edge Computing (Automatisation d'irrigation)
        if latest_hum < SEUIL_SEC and not pump_is_on:
            publish_mqtt_alert("ALERTE_SECHERESSE", f"Humidité critique ({latest_hum}% < {SEUIL_SEC}%). Activation de la pompe !")
            await send_coap_pump_command("ON")
        elif latest_hum > SEUIL_HUMIDE and pump_is_on:
            publish_mqtt_alert("IRRIGATION_TERMINEE", f"Humidité optimale atteinte ({latest_hum}% > {SEUIL_HUMIDE}%). Arrêt de la pompe.")
            await send_coap_pump_command("OFF")

if __name__ == "__main__":
    asyncio.run(gateway_loop())
import time
import random
import socket
import cbor2
import os
# Configuration réseau (vers notre future Gateway)
GATEWAY_IP = "127.0.0.1"
GATEWAY_PORT = 33033  # Port UDP kima f TP1

# État initial d-l'ard (Simulation physique)
soil_humidity = 45.0   # % (kat-n9es m3a l-we9t hit trab kay-nchef)
air_temp = 24.5        # °C

def apply_delta_encoding(values):
    """
    Transforme une liste [4500, 4480, 4450] en delta [4500, -20, -30]
    (Les valeurs sont multipliées par 100 bach n-khedmo b des entiers kima f TP1/TP2)
    """
    if not values:
        return []
    int_values = [int(round(v * 100)) for v in values]
    deltas = [int_values[0]]
    for i in range(1, len(int_values)):
        deltas.append(int_values[i] - int_values[i - 1])
    return deltas

def build_senml_cbor_payload(device_urn, base_time, humidity_deltas, temp_values, period=2):
    """
    Construit une structure SenML (RFC 8428) avec clés compactes et l'encode en CBOR.
    """
    senml_records = [
        # Record 0 : Base Name (bn), Base Time (bt), Base Unit (bu), et 1ère valeur d-humidite
        {
            "bn": device_urn,
            "bt": base_time,
            "bu": "%RH",
            "n": "soil_humidity_delta",
            "t": 0,
            "v": humidity_deltas[0]
        }
    ]
    
    # Ajout des deltas suivants avec décalage temporel (t)
    for i in range(1, len(humidity_deltas)):
        senml_records.append({
            "t": i * period,
            "v": humidity_deltas[i]
        })
        
    # Ajout de la température moyenne du batch
    avg_temp = round(sum(temp_values) / len(temp_values), 2)
    senml_records.append({
        "n": "temperature",
        "u": "Cel",
        "t": (len(humidity_deltas) - 1) * period,
        "v": avg_temp
    })

    # Sérialisation en CBOR (binaire)
    cbor_bytes = cbor2.dumps(senml_records)
    return senml_records, cbor_bytes

def run_sensor():
    global soil_humidity, air_temp
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    device_urn = "urn:dev:mac:agro_node_01:"
    
    print(f"🌱 Démarrage du nœud capteur [{device_urn}]...")
    
    while True:
        humidity_batch = []
        temp_batch = []
        base_time = int(time.time())
        
        # Accumulation de 5 mesures (1 mesure kola 2 secondes = 10s par paquet)
        for step in range(5):
            # Vérifier wach l-pompe khddama (s9i en cours)
            pump_active = False
            if os.path.exists("pump_state.json"):
                try:
                    with open("pump_state.json", "r") as f:
                        pump_active = json.load(f).get("pump_on", False)
                except Exception:
                    pass

            if pump_active:
                # L-ma khddam -> r-rtouba kat-tle3 !
                soil_humidity = min(85.0, soil_humidity + random.uniform(1.5, 2.5))
                etat_str = "💧 S9I ON"
            else:
                # Trab kay-nchef b chwiya
                soil_humidity = max(10.0, soil_humidity - random.uniform(0.3, 0.9))
                etat_str = "☀️ S9I OFF"

            air_temp = round(air_temp + random.uniform(-0.2, 0.2), 2)
            humidity_batch.append(soil_humidity)
            temp_batch.append(air_temp)
            print(f"  [Mesure {step+1}/5] ({etat_str}) Humidité Sol: {soil_humidity:.2f}% | Temp: {air_temp}°C")
            time.sleep(2)
        # 1. Compression Delta
        deltas = apply_delta_encoding(humidity_batch)
        
        # 2. Formatage SenML + Encodage CBOR
        senml_json, cbor_payload = build_senml_cbor_payload(
            device_urn, base_time, deltas, temp_batch, period=2
        )
        
        # Comparaison taille JSON vs CBOR (Argument wa3er l-soutenance !)
        import json
        json_size = len(json.dumps(senml_json).encode('utf-8'))
        cbor_size = len(cbor_payload)
        gain = round((1 - cbor_size / json_size) * 100, 1)
        
        print(f"\n📦 Paquet prêt à l'envoi :")
        print(f"   -> Deltas calculés : {deltas}")
        print(f"   -> Taille JSON : {json_size} octets | Taille CBOR : {cbor_size} octets (Gain: -{gain}%)")
        print(f"   -> Hex CBOR : {cbor_payload.hex()[:60]}...\n")
        
        # Envoi UDP vers la Gateway
        sock.sendto(cbor_payload, (GATEWAY_IP, GATEWAY_PORT))

if __name__ == "__main__":
    run_sensor()
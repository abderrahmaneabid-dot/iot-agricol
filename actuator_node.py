import asyncio
import json
import cbor2
import aiocoap
import aiocoap.resource as resource

STATE_FILE = "pump_state.json"

def save_pump_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump({"pump_on": state}, f)

class PumpStateResource(resource.Resource):
    """
    Ressource ROA : /pompe/etat
    Supporte GET (RETRIEVE) et PUT (UPDATE) avec encodage CBOR/JSON
    """
    def __init__(self):
        super().__init__()
        self.pump_on = False
        save_pump_state(self.pump_on)

    async def render_get(self, request):
        payload = {"device": "pompe_irrigation_01", "etat": "ON" if self.pump_on else "OFF"}
        # Réponse en CBOR compact
        return aiocoap.Message(payload=cbor2.dumps(payload), content_format=60)  # 60 = application/cbor

    async def render_put(self, request):
        try:
            # Décodage CBOR (ou fallback JSON)
            try:
                data = cbor2.loads(request.payload)
            except Exception:
                data = json.loads(request.payload.decode("utf-8"))

            nouvel_etat = str(data.get("etat", "")).upper()
            if nouvel_etat in ["ON", "OFF"]:
                self.pump_on = (nouvel_etat == "ON")
                save_pump_state(self.pump_on)
                status_icon = "💧 [ON]" if self.pump_on else "🛑 [OFF]"
                print(f"\n⚡ Commande CoAP PUT reçue -> Pompe d'arrosage : {status_icon}")

                response_data = {"status": "UPDATED", "etat": nouvel_etat}
                return aiocoap.Message(
                    code=aiocoap.CHANGED,
                    payload=cbor2.dumps(response_data),
                    content_format=60
                )
            else:
                return aiocoap.Message(code=aiocoap.BAD_REQUEST, payload=b"Etat invalide (ON/OFF)")
        except Exception as e:
            return aiocoap.Message(code=aiocoap.BAD_REQUEST, payload=str(e).encode("utf-8"))

async def main():
    # Arbre des ressources CoAP (ROA)
    root = resource.Site()
    # Standard Discovery (/.well-known/core)
    root.add_resource(['.well-known', 'core'], resource.WKCResource(root.get_resources_as_linkheader))
    # Ressource de la pompe
    root.add_resource(['pompe', 'etat'], PumpStateResource())

    print("🚰 Démarrage de l'Actionneur CoAP (Pompe) sur coap://127.0.0.1:5683 ...")
    print("   -> Ressources exposées : /.well-known/core et /pompe/etat (GET / PUT)")
    await aiocoap.Context.create_server_context(root, bind=("127.0.0.1", 5683))
    await asyncio.get_running_loop().create_future()

if __name__ == "__main__":
    asyncio.run(main())
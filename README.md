# Smart Agro IoT

Système IoT hybride de télésurveillance et de régulation automatique de l'irrigation, développé dans le cadre du module Internet des Objets (Pr. Hafssa Benaboud — Faculté des Sciences, Université Mohammed V de Rabat).

## Architecture

- **Capteurs virtuels (`sensors_node.py`)** : émulation de l'humidité du sol et de la température ambiante, regroupement par lot (5 mesures), encodage delta et sérialisation **SenML (RFC 8428) + CBOR** envoyée en UDP (`127.0.0.1:33033`).
- **Actionneur CoAP (`actuator_node.py`)** : serveur CoAP ROA sur `coap://127.0.0.1:5683` exposant `/.well-known/core` et `/pompe/etat` (`GET` / `PUT` en CBOR) avec synchronisation de l'état via `pump_state.json`.
- **Passerelle IoT (`iot_gateway.py`)** : découverte dynamique, reconstruction des séries temporelles, décision Edge (`< 32.0 %` pour activer la pompe, `> 55.0 %` pour l'arrêter), alertes **MQTT** (`agro/alertes`) et stockage **MongoDB** avec repli automatique sur `agro_data.json`.
- **Tableau de bord (`dashboard/app.py` & `dashboard/templates/index.html`)** : interface Flask sur `http://127.0.0.1:5000` (thème clair, police Cairo, suivi en temps réel, commande manuelle CoAP, journal repliable et export JSON/CSV).
- **Lanceur groupé (`run_all.sh`)** : démarrage et arrêt propre des 4 services avec redirection des logs en UTF-8 (`PYTHONUTF8=1`).

## Structure du dépôt

```text
smart-agro-iot/
├── sensors_node.py
├── actuator_node.py
├── iot_gateway.py
├── run_all.sh
├── requirements.txt
└── dashboard/
    ├── app.py
    └── templates/
        └── index.html

```

# Installation

Bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
Exécution
Option 1 — Tout lancer en une commande (Git Bash / MINGW64)
Bash
bash run_all.sh
Puis ouvrir http://127.0.0.1:5000.

# Option 2 — Lancer chaque service dans un terminal séparé

Bash
python actuator_node.py
python iot_gateway.py
python sensors_node.py
python dashboard/app.py

# Limites actuelles et perspectives

Le système traite un cas d'irrigation général sans profils de dosage spécifiques par type de culture.

Les capteurs et la pompe sont émulés logiciellement ; MongoDB et le broker MQTT basculent automatiquement en mode repli/simulation s'ils ne sont pas démarrés localement.

Perspectives : profils agronomiques multi-cultures, sécurité transport (DTLS/TLS), gestion complète LwM2M/OTA et déploiement multi-parcelles.

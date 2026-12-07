"""Constantes de l'intégration Galaxy GD48."""
DOMAIN = "galaxy_gd48"

CONF_PORT = "port"
CONF_ACCOUNT = "account"  # ancienne clé (création initiale), conservée pour compatibilité
CONF_CLIENT_CODE = "client_code"  # code client SIA, modifiable dans les options
CONF_ALT_ACK = "alt_ack"

DEFAULT_PORT = 10000

EVENT_GALAXY = f"{DOMAIN}_event"
CONF_MODULE_HOST = "module_host"
CONF_CMD_CODE = "cmd_code"
CONF_KEYPAD_CODE = "keypad_code"
CONF_COMM_TIMEOUT = "cyclic_timeout_min"
DEFAULT_COMM_TIMEOUT_MIN = 70  # test cyclique toutes les 60 min dans RSS + marge

# États de la centrale affichés dans HA
STATE_OFF = "Arrêt"
STATE_TOTAL = "Totale"
STATE_PARTIAL = "Partielle"
STATE_INTRUSION = "Intrusion"
STATES = [STATE_OFF, STATE_TOTAL, STATE_PARTIAL, STATE_INTRUSION]
CYCLIC_OK = "OK"
CYCLIC_FAULT = "Défaut"

# Codes observés sur la GD48 (clavier et clé ESP32) :
#   MES totale -> CL   MES partielle -> CG   MHS -> OG (clavier) / OP (clé)   fin d'alarme -> OR
ARMED_TOTAL_CODES = {"CL", "CF", "CP"}
ARMED_PARTIAL_CODES = {"CG"}
DISARMED_CODES = {"OG", "OP", "OR"}
INTRUSION_ON = {"BA", "FA", "PA", "HA"}
INTRUSION_OFF = {"BC", "OG", "OP", "OR", "CL", "CG", "CF", "CP"}
EVENT_GALAXY_TEXT = f"{DOMAIN}_text"

FR_NAMES = {
    "BA": "Alarme intrusion", "BR": "Fin d'alarme intrusion", "BB": "Zone exclue", "BU": "Zone réintégrée",
    "CL": "MES totale", "CG": "MES partielle", "CF": "Mise en service forcée",
    "CI": "Défaut de mise en service", "OP": "MHS", "OG": "MHS", "OR": "Arrêt d'alarme", "BC": "Alarme annulée", "BV": "Alarme confirmée",
    "TA": "Autoprotection", "TR": "Fin d'autoprotection", "AT": "Défaut secteur", "AR": "Retour secteur",
    "YT": "Défaut batterie", "YR": "Retour batterie", "RP": "Test cyclique", "FA": "Alarme incendie",
    "FR": "Fin d'alarme incendie", "PA": "Alarme panique", "PR": "Fin d'alarme panique",
    "HA": "Alarme agression", "HR": "Fin d'alarme agression",
}

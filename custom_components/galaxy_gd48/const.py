"""Constantes de l'intégration Galaxy GD48."""
DOMAIN = "galaxy_gd48"

CONF_PORT = "port"
CONF_ACCOUNT = "account"
CONF_ZONE_FIRST = "zone_first"
CONF_ZONE_LAST = "zone_last"
CONF_ALT_ACK = "alt_ack"

DEFAULT_PORT = 10000
DEFAULT_ZONE_FIRST = 1001
DEFAULT_ZONE_LAST = 1028

EVENT_GALAXY = f"{DOMAIN}_event"
CONNECTIVITY_TIMEOUT_HOURS = 26  # test cyclique toutes les 24 h

ARMED_CODES = {"CL", "CG", "CF", "CP"}
DISARMED_CODES = {"OP", "OG"}
TRIGGER_CODES = {"BA", "FA", "PA", "HA"}
ZONE_ALARM_ON = {"BA", "FA", "PA", "HA", "TA"}
ZONE_ALARM_OFF = {"BR", "FR", "PR", "HR", "TR"}
ZONE_BYPASS_ON = {"BB"}
ZONE_BYPASS_OFF = {"BU"}

FR_NAMES = {
    "BA": "Alarme intrusion", "BR": "Fin d'alarme intrusion", "BB": "Zone exclue", "BU": "Zone réintégrée",
    "CL": "Mise en service", "CG": "Mise en service d'un groupe", "CF": "Mise en service forcée",
    "CI": "Défaut de mise en service", "OP": "Mise hors service", "OG": "Mise hors service d'un groupe",
    "TA": "Autoprotection", "TR": "Fin d'autoprotection", "AT": "Défaut secteur", "AR": "Retour secteur",
    "YT": "Défaut batterie", "YR": "Retour batterie", "RP": "Test cyclique", "FA": "Alarme incendie",
    "FR": "Fin d'alarme incendie", "PA": "Alarme panique", "PR": "Fin d'alarme panique",
    "HA": "Alarme agression", "HR": "Fin d'alarme agression",
}

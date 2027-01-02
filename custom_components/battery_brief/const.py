"""Constantes de Battery Brief."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "battery_brief"
NAME: Final = "Battery Brief"
VERSION: Final = "0.1.4"

# Réglages de l'intégration (options)
CONF_DEFAULT_THRESHOLD: Final = "default_threshold"
CONF_UNAVAILABLE_HOURS: Final = "unavailable_hours"

# Seuil de pile basse : plage réglable (décision de Mathieu, 2026-12-02)
THRESHOLD_MIN: Final = 10
THRESHOLD_MAX: Final = 30
DEFAULT_THRESHOLD: Final = 15
# Seuil proposé quand on quitte une dérogation (haut de la plage, validé le 2026-12-02)
RETURN_THRESHOLD: Final = 30
# Plafond d'un seuil dérogé (au-delà, la relève n'a plus de sens)
DEROGATION_MAX: Final = 90

# Indisponibilité avérée au-delà de ce délai (décision de Mathieu : 24 h)
DEFAULT_UNAVAILABLE_HOURS: Final = 24
UNAVAILABLE_HOURS_MIN: Final = 6
UNAVAILABLE_HOURS_MAX: Final = 168

# Une remontée d'au moins RISE_POINTS points fait demander si la pile a été changée
RISE_POINTS: Final = 25
# Marge ajoutée au niveau d'extinction appris pour fixer le seuil de l'appareil
LEARNED_MARGIN: Final = 5
# Une alerte de pile basse se réarme quand le niveau repasse HYSTERESIS points au-dessus
HYSTERESIS: Final = 5

# Appareil suspect : pile qui baisse SUSPECT_FACTOR fois plus vite que la référence
SUSPECT_FACTOR: Final = 3.0
RATE_MIN_DAYS: Final = 7
RATE_MIN_DROP: Final = 5.0
# Baisse rapide : calculée avant RATE_MIN_DAYS jours quand la pile a perdu au moins
# FAST_MIN_DROP points depuis la première mesure du cycle, après FAST_MIN_HOURS heures.
FAST_MIN_HOURS: Final = 12
FAST_MIN_DROP: Final = 20.0
# Une pile qui se viderait en moins de 10 jours est anormale pour tout appareil.
FAST_RATE: Final = 10.0
DAYS_PER_MONTH: Final = 30.44

# Indisponibilité groupée : au moins GATEWAY_MIN piles d'une même intégration,
# et au moins la moitié de celles qu'elle porte.
GATEWAY_MIN: Final = 3
GATEWAY_SHARE: Final = 0.5

CHECK_INTERVAL: Final = timedelta(minutes=15)
STORE_VERSION: Final = 1
MAX_CYCLES: Final = 20
MAX_SAMPLES: Final = 400

# Page (Hub SDR)
PANEL_URL_PATH: Final = "battery-brief"
PANEL_COMPONENT: Final = "battery-brief-panel"
PANEL_ICON: Final = "mdi:battery-heart-variant"
STATIC_URL: Final = "/battery_brief_static"
SITE_URL: Final = "https://www.systemedomotiqueresilient.fr/integrations/battery-brief/"

# Réparations (questions à l'administrateur)
ISSUE_NEW_BATTERIES: Final = "new_batteries"
ISSUE_REPLACED: Final = "battery_replaced"
ISSUE_DEROGATION: Final = "threshold_derogation"

# Réponses aux questions
ANSWER_YES: Final = "yes"
ANSWER_NO: Final = "no"
ANSWER_KEEP: Final = "keep"
ANSWER_RANGE: Final = "range"
ANSWER_CONFIRM: Final = "confirm"
ANSWER_REFUSE: Final = "refuse"

QUESTION_NEW: Final = "new"
QUESTION_REPLACED: Final = "replaced"
QUESTION_DEROGATION: Final = "derogation"

# Signal interne : les données ont changé (capteurs et panneau)
SIGNAL_UPDATED: Final = f"{DOMAIN}_updated"

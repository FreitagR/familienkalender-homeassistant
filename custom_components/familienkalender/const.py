"""Konstanten der Familienkalender-Integration."""

from datetime import timedelta

DOMAIN = "familienkalender"

CONF_URL = "url"
CONF_TOKEN = "token"

# Home Assistant fragt die App ab (funktioniert auch hinter DS-Lite/CGNAT)
SCAN_INTERVAL = timedelta(seconds=30)

# So weit voraus kennen die Kalender ihren „nächsten Termin“
UPCOMING_DAYS = 7

# Größter Zeitraum pro Abfrage an /api/ha/events
MAX_RANGE_DAYS = 120

# Ferien, Müll, Essen, Wechselmodell, Geburtstage ändern sich selten
EXTRAS_INTERVAL = timedelta(minutes=10)

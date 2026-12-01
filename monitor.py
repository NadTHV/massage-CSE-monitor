"""Surveille la page SuperSaaS des massages du CE et envoie un e-mail
quand un creneau devient disponible.

Variables d'environnement attendues :
- SUPERSAAS_EMAIL / SUPERSAAS_PASSWORD : identifiants du compte SuperSaaS
- GMAIL_USER / GMAIL_APP_PASSWORD      : compte Gmail utilise pour envoyer l'alerte
- ALERT_TO (optionnel)                  : adresse destinataire (defaut EMAIL_REDACTED)
- NTFY_TOPIC (optionnel)                : sujet ntfy.sh pour recevoir une notification push
                                           sur le telephone en plus de l'e-mail
- RESEND_MINUTES (optionnel)            : delai avant de renvoyer une alerte si des
                                           creneaux restent disponibles (defaut 120 min)
"""

import json
import os
import smtplib
import sys
from datetime import datetime
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

import requests

BASE = "https://www.supersaas.fr"
SCHEDULE_ID = "SCHEDULE_ID_REDACTED"
SCHEDULE_NAME = "SCHEDULE_NAME_REDACTED"
AFTER_PATH = f"/schedule/{SCHEDULE_ID}/{SCHEDULE_NAME}?view=free"
LOGIN_URL = f"{BASE}/schedule/login/{SCHEDULE_ID}/{SCHEDULE_NAME}?after={requests.utils.quote(AFTER_PATH, safe='')}"
FREE_URL = f"{BASE}{AFTER_PATH}"

NO_SLOTS_TEXT = "Aucun cr\u00e9neau disponible trouv\u00e9"
LOGIN_MARKER = "S\u2019identifier pour l\u2019agenda"  # uniquement present sur la page de connexion

STATE_FILE = "state.json"
TZ_PARIS = ZoneInfo("Europe/Paris")
START_HOUR = 6
END_HOUR = 22  # borne exclusive -> surveillance active de 06:00 a 21:59

RESEND_MINUTES = int(os.environ.get("RESEND_MINUTES", "120"))


def in_watch_window(now_paris: datetime) -> bool:
    return START_HOUR <= now_paris.hour < END_HOUR


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    return {"status": "none", "last_alert": None}


def save_state(state: dict) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f)


def send_email(subject: str, body: str) -> None:
    gmail_user = os.environ["GMAIL_USER"]
    gmail_pass = os.environ["GMAIL_APP_PASSWORD"]
    to_email = os.environ.get("ALERT_TO", "EMAIL_REDACTED")

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = gmail_user
    msg["To"] = to_email

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(gmail_user, gmail_pass)
        server.sendmail(gmail_user, [to_email], msg.as_string())


def send_push(title: str, body: str) -> None:
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        return  # notification push non configuree, on l'ignore simplement
    try:
        # On utilise l'API JSON de ntfy (et non les en-tetes HTTP) car les en-tetes
        # doivent etre en latin-1 et ne supportent pas les emojis du titre/message.
        requests.post(
            "https://ntfy.sh/",
            json={
                "topic": topic,
                "title": title,
                "message": body,
                "priority": 5,
                "tags": ["rotating_light"],
            },
            timeout=10,
        )
    except requests.RequestException as exc:
        print(f"Echec envoi notification push ntfy : {exc}")


def send_alert(subject: str, body: str) -> None:
    send_email(subject, body)
    send_push(subject, body)


def login(session: requests.Session) -> bool:
    email = os.environ["SUPERSAAS_EMAIL"]
    password = os.environ["SUPERSAAS_PASSWORD"]

    session.get(LOGIN_URL, timeout=20)  # recupere les cookies initiaux
    resp = session.post(
        LOGIN_URL,
        data={"name": email, "password": password, "remember": "K"},
        timeout=20,
        allow_redirects=True,
    )
    return LOGIN_MARKER not in resp.text


def main() -> None:
    now_paris = datetime.now(TZ_PARIS)
    if not in_watch_window(now_paris):
        print(f"Hors plage horaire de surveillance ({now_paris.isoformat()}), arret.")
        return

    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})

    if not login(session):
        print("Echec de connexion SuperSaaS.")
        send_alert(
            "\u26a0\ufe0f Surveillance massages CE : echec de connexion",
            "Le script n'a pas reussi a se connecter a SuperSaaS.\n"
            "Verifie que l'email / mot de passe sont toujours valides (secrets du depot).",
        )
        sys.exit(1)

    resp = session.get(FREE_URL, timeout=20)
    page = resp.text

    # --- Diagnostic temporaire : a retirer une fois le probleme identifie ---
    import re

    print(f"[diag] URL finale apres redirection : {resp.url}")
    print(f"[diag] Taille de la page recue : {len(page)} caracteres")
    print(f"[diag] Contient 'login'/'identifier' : {'identifier' in page.lower()}")
    print(f"[diag] Nombre de balises <script> : {page.lower().count('<script')}")

    # Texte visible approximatif (tags retires) pour voir ce que contient vraiment
    # la page HTML brute recue (sans execution JavaScript).
    text_only = re.sub(r"<script[^>]*>.*?</script>", " ", page, flags=re.S | re.I)
    text_only = re.sub(r"<style[^>]*>.*?</style>", " ", text_only, flags=re.S | re.I)
    text_only = re.sub(r"<[^>]+>", " ", text_only)
    text_only = re.sub(r"\s+", " ", text_only).strip()
    print(f"[diag] Texte visible (sans balises), {len(text_only)} caracteres :")
    print(text_only[:3000])

    # Indices d'un chargement dynamique du contenu (AJAX / JS) a reperer dans les logs
    for hint in ["fetch(", "XMLHttpRequest", "api/", "ajax", "/schedule/free", "data-url", "json"]:
        if hint.lower() in page.lower():
            print(f"[diag] Indice de chargement dynamique trouve : '{hint}'")
    # --- Fin diagnostic temporaire ---

    state = load_state()
    now_epoch = now_paris.timestamp()

    if NO_SLOTS_TEXT in page:
        print("Aucun creneau disponible.")
        state["status"] = "none"
        save_state(state)
        return

    print("Creneau(x) disponible(s) detecte(s) !")
    last_status = state.get("status")
    last_alert = state.get("last_alert")
    should_alert = last_status != "available"
    if not should_alert and last_alert:
        elapsed_min = (now_epoch - last_alert) / 60
        should_alert = elapsed_min >= RESEND_MINUTES

    if should_alert:
        send_alert(
            "\U0001f6a8 Creneau(x) de massage disponible(s) !",
            "Des creneaux sont disponibles sur la page SuperSaaS :\n"
            f"{FREE_URL}\n\n"
            f"Detecte le {now_paris.strftime('%d/%m/%Y a %H:%M')} (heure de Paris).",
        )
        state["last_alert"] = now_epoch

    state["status"] = "available"
    save_state(state)


if __name__ == "__main__":
    main()

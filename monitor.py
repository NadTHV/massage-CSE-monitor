"""Surveille la page SuperSaaS des massages du CE et envoie une alerte
quand un creneau devient disponible.

La page du planning SuperSaaS charge son contenu dynamiquement via
JavaScript (le planning n'existe pas dans le HTML brut). On utilise donc
Playwright (navigateur headless) pour charger la page comme le ferait un
vrai navigateur, puis on lit le texte reellement affiche.

Variables d'environnement attendues :
- SUPERSAAS_EMAIL / SUPERSAAS_PASSWORD : identifiants du compte SuperSaaS
- SUPERSAAS_SCHEDULE_ID / SUPERSAAS_SCHEDULE_NAME : identifiants du planning
                                           SuperSaaS a surveiller (visibles dans l'URL
                                           de la page, ex: supersaas.fr/schedule/<ID>/<NOM>)
- GMAIL_USER / GMAIL_APP_PASSWORD      : compte Gmail utilise pour envoyer l'alerte
- ALERT_TO                               : adresse e-mail destinataire des alertes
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
from playwright.sync_api import sync_playwright

BASE = "https://www.supersaas.fr"
SCHEDULE_ID = os.environ["SUPERSAAS_SCHEDULE_ID"]
SCHEDULE_NAME = os.environ["SUPERSAAS_SCHEDULE_NAME"]
AFTER_PATH = f"/schedule/{SCHEDULE_ID}/{SCHEDULE_NAME}?view=free"
FREE_URL = f"{BASE}{AFTER_PATH}"

NO_SLOTS_TEXT = "Aucun cr\u00e9neau disponible trouv\u00e9"
LOGIN_MARKER = "S\u2019identifier pour l\u2019agenda"  # uniquement present sur la page de connexion

STATE_FILE = "state.json"
TZ_PARIS = ZoneInfo("Europe/Paris")
START_HOUR = 8
END_HOUR = 22  # borne exclusive -> surveillance active de 08:00 a 21:59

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
    to_email = os.environ["ALERT_TO"]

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


def fetch_schedule_text() -> tuple[bool, str]:
    """Se connecte via un navigateur headless et renvoie (connexion_ok, texte_visible)."""
    email = os.environ["SUPERSAAS_EMAIL"]
    password = os.environ["SUPERSAAS_PASSWORD"]

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(30000)

        page.goto(FREE_URL, wait_until="networkidle")

        if page.locator("#name").count() > 0:
            # Pas encore connecte : on remplit le formulaire d'identification.
            page.fill("#name", email)
            page.fill("#password", password)
            page.click("button[type=submit]")
            page.wait_for_load_state("networkidle")

        body_text = page.inner_text("body")
        connected = LOGIN_MARKER not in body_text

        if connected:
            # S'assurer d'etre bien sur la vue des creneaux libres et laisser
            # le temps au planning (charge en Ajax) de s'afficher.
            if page.url.split("?")[0] != FREE_URL.split("?")[0] or "view=free" not in page.url:
                page.goto(FREE_URL, wait_until="networkidle")
            page.wait_for_timeout(1500)
            body_text = page.inner_text("body")

        browser.close()
        return connected, body_text


def main() -> None:
    now_paris = datetime.now(TZ_PARIS)
    if not in_watch_window(now_paris):
        print(f"Hors plage horaire de surveillance ({now_paris.isoformat()}), arret.")
        return

    connected, page_text = fetch_schedule_text()

    if not connected:
        print("Echec de connexion SuperSaaS.")
        send_alert(
            "\u26a0\ufe0f Surveillance massages CE : echec de connexion",
            "Le script n'a pas reussi a se connecter a SuperSaaS.\n"
            "Verifie que l'email / mot de passe sont toujours valides (secrets du depot).",
        )
        sys.exit(1)

    state = load_state()
    now_epoch = now_paris.timestamp()

    if NO_SLOTS_TEXT in page_text:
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


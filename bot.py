import requests
import json
import time
import os
from datetime import datetime

# ─── CONFIGURATION ───────────────────────────────────────────────
TELEGRAM_TOKEN = "8637163627:AAHhdpWe8wFfNhCaHNMrDs1So3GvQhCLui4"       # Remplacez par votre token BotFather
TELEGRAM_CHAT_ID = "1758870973"  # Remplacez par votre chat ID
CHECK_INTERVAL = 300                      # Vérification toutes les 5 minutes (en secondes)
SEARCH_QUERY = "herno"
SEEN_FILE = "seen_ids.json"
# ─────────────────────────────────────────────────────────────────

VINTED_SEARCH_URL = "https://www.vinted.fr/api/v2/catalog/items"
VINTED_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    "Referer": "https://www.vinted.fr/",
    "Origin": "https://www.vinted.fr",
}

VINTED_PARAMS = {
    "search_text": SEARCH_QUERY,
    "order": "newest_first",
    "per_page": 96,
    "page": 1,
}


def load_seen_ids():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r") as f:
            return set(json.load(f))
    return set()


def save_seen_ids(ids):
    with open(SEEN_FILE, "w") as f:
        json.dump(list(ids), f)


def get_vinted_session_cookie():
    """Récupère un cookie de session valide depuis Vinted."""
    session = requests.Session()
    try:
        session.get("https://www.vinted.fr/", headers=VINTED_HEADERS, timeout=10)
    except Exception:
        pass
    return session


def fetch_listings(session):
    """Récupère les annonces Herno sur Vinted."""
    try:
        response = session.get(
            VINTED_SEARCH_URL,
            headers=VINTED_HEADERS,
            params=VINTED_PARAMS,
            timeout=15,
        )
        if response.status_code == 200:
            data = response.json()
            return data.get("items", [])
        else:
            print(f"[{now()}] Erreur HTTP {response.status_code} lors de la requête Vinted")
            return []
    except Exception as e:
        print(f"[{now()}] Erreur lors de la récupération des annonces : {e}")
        return []


def send_telegram_message(text, photo_url=None):
    """Envoie un message (avec ou sans photo) via Telegram."""
    base_url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
    try:
        if photo_url:
            resp = requests.post(
                f"{base_url}/sendPhoto",
                data={
                    "chat_id": TELEGRAM_CHAT_ID,
                    "photo": photo_url,
                    "caption": text,
                    "parse_mode": "HTML",
                },
                timeout=10,
            )
        else:
            resp = requests.post(
                f"{base_url}/sendMessage",
                data={
                    "chat_id": TELEGRAM_CHAT_ID,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": False,
                },
                timeout=10,
            )
        if resp.status_code != 200:
            print(f"[{now()}] Erreur Telegram : {resp.text}")
    except Exception as e:
        print(f"[{now()}] Impossible d'envoyer le message Telegram : {e}")


def format_message(item):
    """Formate le message de notification pour un article."""
    title = item.get("title", "Sans titre")
    price = item.get("price", {})
    amount = price.get("amount", "?")
    currency = price.get("currency_code", "EUR")
    size = item.get("size_title", "N/A")
    brand = item.get("brand_title", "Herno")
    condition = item.get("status", "N/A")
    url = f"https://www.vinted.fr/items/{item.get('id')}"

    condition_map = {
        "new_with_tags": "Neuf avec étiquettes",
        "new_without_tags": "Neuf sans étiquettes",
        "very_good": "Très bon état",
        "good": "Bon état",
        "satisfactory": "Satisfaisant",
    }
    condition_fr = condition_map.get(condition, condition)

    msg = (
        f"🆕 <b>Nouveau produit Herno sur Vinted !</b>\n\n"
        f"📦 <b>{title}</b>\n"
        f"🏷️ Marque : {brand}\n"
        f"💶 Prix : <b>{amount} {currency}</b>\n"
        f"📐 Taille : {size}\n"
        f"✅ État : {condition_fr}\n\n"
        f"🔗 <a href='{url}'>Voir l'annonce</a>"
    )
    return msg


def get_photo_url(item):
    """Extrait l'URL de la première photo de l'annonce."""
    photos = item.get("photos", [])
    if photos:
        return photos[0].get("url") or photos[0].get("full_size_url")
    return None


def now():
    return datetime.now().strftime("%H:%M:%S")


def check_new_items(session, seen_ids):
    """Vérifie les nouvelles annonces et notifie."""
    items = fetch_listings(session)
    new_count = 0

    for item in items:
        item_id = str(item.get("id"))
        if item_id not in seen_ids:
            seen_ids.add(item_id)
            msg = format_message(item)
            photo = get_photo_url(item)
            send_telegram_message(msg, photo_url=photo)
            new_count += 1
            time.sleep(1)  # Évite le spam Telegram

    save_seen_ids(seen_ids)
    return new_count, len(items)


def main():
    print("=" * 50)
    print("  🤖 Bot Vinted — Surveillance Herno")
    print("=" * 50)
    print(f"  Intervalle : toutes les {CHECK_INTERVAL // 60} minutes")
    print(f"  Recherche  : « {SEARCH_QUERY} »")
    print("=" * 50)

    # Envoi d'un message de démarrage
    send_telegram_message(
        "🤖 <b>Bot Herno démarré !</b>\n"
        f"Je surveille Vinted pour les nouveaux produits <b>Herno</b>.\n"
        f"Vérification toutes les <b>{CHECK_INTERVAL // 60} minutes</b>."
    )

    seen_ids = load_seen_ids()
    session = get_vinted_session_cookie()

    # Première passe : on mémorise sans notifier
    print(f"[{now()}] Initialisation — mémorisation des annonces existantes...")
    items = fetch_listings(session)
    for item in items:
        seen_ids.add(str(item.get("id")))
    save_seen_ids(seen_ids)
    print(f"[{now()}] {len(items)} annonces mémorisées. Surveillance en cours...")

    while True:
        try:
            time.sleep(CHECK_INTERVAL)
            # Renouvelle la session périodiquement
            session = get_vinted_session_cookie()
            new_count, total = check_new_items(session, seen_ids)
            print(f"[{now()}] Vérification : {total} annonces trouvées, {new_count} nouvelles.")
        except KeyboardInterrupt:
            print("\n[!] Bot arrêté manuellement.")
            send_telegram_message("⛔ Bot Herno arrêté.")
            break
        except Exception as e:
            print(f"[{now()}] Erreur inattendue : {e}")
            time.sleep(60)


if __name__ == "__main__":
    main()

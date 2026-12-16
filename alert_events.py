import hashlib
import json
import os
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

# ==========================================
# 1. CONFIGURATION DES SITES À SURVEILLER
# ==========================================
# Remplace les URLs ci-dessous par les vraies pages Agenda / Actualités
SITES = [
    {"nom": "Centre Wallonie-Bruxelles (Exemple)", "url": "https://www.wbi.be/"},
        {"nom": "Eventbrite Kinshasa", "url": "https://www.eventbrite.fr/d/democratic-republic-of-the-congo/kinshasa/"},
    {"nom": "Centre Culturel de Kinshasa", "url": "https://centreculturel.cd/agenda"},
    {"nom": "Silikin Village Événements", "url": "https://www.silikinvillage.com/evenements/"},
    {"nom": "Institut Français RDC Événements", "url": "https://www.ifrdc.org/evenements"},
    {"nom": "CCK Événements", "url": "https://cck-cd.com/evenements/"},
    {"nom": "Académie des Beaux-Arts Kinshasa Blog", "url": "https://academie-kinshasa.cd/index.php/blog-full-right-sidebar-with-frame/"},
    {"nom": "CCIFE RD Congo Actualités", "url": "https://www.ccife-rdcongo.org/actualites.html"},
    {"nom": "Numerico Agenda", "url": "https://numerico.cd/fr/agenda"},
    {"nom": "Numerico Événements à venir", "url": "https://numerico.cd/fr/categorie/evenements-a-venir"},
    {"nom": "Youth CD", "url": "https://www.youth.cd/"},
    {"nom": "RDC Financial Forum", "url": "https://rdcfinancialforum.cd/"},
    {"nom": "Fintech243 Palabres Fintech", "url": "https://fintech243.com/fr/palabres-fintech/"},
    {"nom": "Ingenious City Actualités", "url": "https://www.ingeniouscity.com/actualites/"},
    {"nom": "ACP Économie", "url": "https://acp.cd/economie/"},
    {"nom": "ADN Actualités", "url": "https://adn.cd/fr/actualites/"},
    {"nom": "Somba Ticket", "url": "https://sombaticket.com/"},
    {"nom": "Texaf Bilembo", "url": "https://www.texaf-bilembo.com/"},
    {"nom": "PNUD RDC Actualités", "url": "https://www.undp.org/fr/drcongo/actualites"},
    {"nom": "PNUD RDC Emplois", "url": "https://www.undp.org/fr/drcongo/emplois"},
    {"nom": "Banque Mondiale RDC Événements", "url": "https://www.banquemondiale.org/fr/country/drc/events"},
    {"nom": "Banque Mondiale RDC Jeunes", "url": "https://www.banquemondiale.org/fr/news/all?qterm=RDC+jeunes"},
    {"nom": "FSPEEJ RDC", "url": "https://fspeej-rdc.com/"},
    # Ajoute d'autres sites ici en suivant le même modèle :
    # {"nom": "Autre Organisation", "url": "https://exemple.org/evenements"},
]

# Mots-clés par thématique (en minuscules)
THEMES = {
    "Jeunesse": [
        "jeune",
        "jeunesse",
        "étudiant",
        "leadership",
        "volontariat",
        "incubateur",
        "hackathon",
    ],
    "Culture": [
        "culture",
        "exposition",
        "concert",
        "projection",
        "théâtre",
        "festival",
        "spectacle",
        "cinéma",
    ],
    "Formations": [
        "formation",
        "atelier",
        "bourse",
        "séminaire",
        "conférence",
        "certification",
        "candidature",
        "appel à",
    ],
}

MEMORY_FILE = "seen_events.json"

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")


def load_seen():
  if os.path.exists(MEMORY_FILE):
    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
      return set(json.load(f))
  return set()


def save_seen(seen_set):
  with open(MEMORY_FILE, "w", encoding="utf-8") as f:
    json.dump(list(seen_set), f, ensure_ascii=False, indent=2)


def detect_themes(text):
  text_lower = text.lower()
  matched = []
  for theme, keywords in THEMES.items():
    if any(kw in text_lower for kw in keywords):
      matched.append(theme)
  return matched


def make_hash(value):
  return hashlib.sha256(value.encode("utf-8")).hexdigest()


def send_telegram(message):
  if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
    print("ERREUR : TELEGRAM_TOKEN ou TELEGRAM_CHAT_ID manquant.")
    return
  url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
  payload = {
      "chat_id": TELEGRAM_CHAT_ID,
      "text": message,
      "parse_mode": "HTML",
      "disable_web_page_preview": False,
  }
  response = requests.post(url, json=payload, timeout=20)
  if response.status_code != 200:
    print("Erreur envoi Telegram :", response.text)


def check_sites():
  seen = load_seen()
  new_count = 0

  headers = {"User-Agent": "Mozilla/5.0 (compatible; EventAlertBot/1.0)"}

  for site in SITES:
    nom_site = site["nom"]
    url_site = site["url"]
    print(f"Vérification de : {nom_site} ({url_site})")

    try:
      resp = requests.get(url_site, headers=headers, timeout=25)
      resp.raise_for_status()
    except Exception as e:
      print(f"  -> Impossible de lire {url_site} : {e}")
      continue

    soup = BeautifulSoup(resp.text, "html.parser")

    for link in soup.find_all("a", href=True):
      title = " ".join(link.get_text().split())
      href = urljoin(url_site, link["href"])

      # On ignore les liens trop courts ou les ancres vides
      if len(title) < 12 or href.startswith("#") or href.startswith("mailto:"):
        continue

      matched_themes = detect_themes(title)
      if not matched_themes:
        continue

      event_id = make_hash(f"{nom_site}|{title}|{href}")
      if event_id not in seen:
        seen.add(event_id)
        new_count += 1

        tags = " • ".join(f"#{t}" for t in matched_themes)
        msg = (
            f"📢 <b>Nouvel événement détecté</b>\n"
            f"🏢 <b>Source :</b> {nom_site}\n"
            f"🏷️ <b>Thématiques :</b> {tags}\n"
            f"📌 <b>Titre :</b> {title}\n"
            f"🔗 <a href=\"{href}\">Voir la page</a>"
        )
        send_telegram(msg)

  save_seen(seen)
  print(f"Terminé. Nouvelles alertes envoyées : {new_count}")


if __name__ == "__main__":
  check_sites()

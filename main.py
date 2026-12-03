import os
from datetime import datetime, timedelta
import serpapi
from notion_client import Client
import requests
# Quanti giorni nel futuro vuoi cercare? (es. 30 giorni da oggi)
GIORNI_ANDATA = 14
# Quanti giorni dura il viaggio? (es. 7 giorni di permanenza)
DURATA_VIAGGIO = 7

# Calcolo automatico delle date
data_andata = (datetime.now() + timedelta(days=GIORNI_ANDATA)).strftime("%Y-%m-%d")
data_ritorno = (datetime.now() + timedelta(days=GIORNI_ANDATA + DURATA_VIAGGIO)).strftime("%Y-%m-%d")
TRATTE_DA_MONITORARE = [
    {
        "nome": "Milano-Roma",
        "departure_id": "LIN",  # Codice IATA aeroporto di partenza
        "arrival_id": "FCO",    # Codice IATA aeroporto di arrivo
        "outbound_date": "data_andata",  # Data di andata (AAAA-MM-GG)
        "return_date": "data_ritorno",    # Data di ritorno (AAAA-MM-GG), rimuovi se solo andata
        "currency": "EUR"
    },
    {
        "nome": "Milano-Bratislava",
        "departure_id": "MXP",  # Codice IATA aeroporto di partenza
        "arrival_id": "BTS",    # Codice IATA aeroporto di arrivo
        "outbound_date": "data_andata",  # Data di andata (AAAA-MM-GG)
        "return_date": "data_ritorno",    # Data di ritorno (AAAA-MM-GG), rimuovi se solo andata
        "currency": "EUR"
    },
    {
        "nome": "Bratilava-kosice",
        "departure_id": "BTS",  # Codice IATA aeroporto di partenza
        "arrival_id": "KSC",    # Codice IATA aeroporto di arrivo
        "outbound_date": "data_andata",  # Data di andata (AAAA-MM-GG)
        "return_date": "data_ritorno",    # Data di ritorno (AAAA-MM-GG), rimuovi se solo andata
        "currency": "EUR"
    },
   {
        "nome": "Roma-Kosice",
        "departure_id": "FCO",  # Codice IATA aeroporto di partenza
        "arrival_id": "KSC",    # Codice IATA aeroporto di arrivo
        "outbound_date": "data_andata",  # Data di andata (AAAA-MM-GG)
        "return_date": "data_ritorno",    # Data di ritorno (AAAA-MM-GG), rimuovi se solo andata
        "currency": "EUR"
    },
]

# Recupera le chiavi API dalle variabili d'ambiente (impostate su GitHub Secrets)
SERPAPI_API_KEY = os.environ.get("SERPAPI_API_KEY")
NOTION_TOKEN = os.environ.get("NOTION_TOKEN")
NOTION_DATABASE_ID = os.environ.get("NOTION_DATABASE_ID")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

# ==========================================
# FUNZIONI
# ==========================================

def cerca_prezzo_volo(tratta):
    """Interroga SerpApi e restituisce il prezzo più basso trovato."""
    client = serpapi.Client(api_key=SERPAPI_API_KEY)
    params = {
        "engine": "google_flights",
        "departure_id": tratta["departure_id"],
        "arrival_id": tratta["arrival_id"],
        "outbound_date": tratta["outbound_date"],
        "return_date": tratta.get("return_date"), # .get() gestisce il caso in cui non ci sia il ritorno
        "currency": tratta["currency"],
        "hl": "it", # Lingua italiana
    }
    # Rimuove il parametro return_date se non è presente per una tratta di sola andata
    if params["return_date"] is None:
        del params["return_date"]

    print(f"Cerco voli per: {tratta['nome']}...")
    results = client.search(params)

    # SerpApi può restituire i risultati in "best_flights" o "other_flights"
    voli = results.get("best_flights") or results.get("other_flights", [])
    
    if not voli:
        print(f"Nessun volo trovato per {tratta['nome']}.")
        return None

    # Trova il prezzo più basso tra le opzioni disponibili
    prezzi = [volo.get("price") for volo in voli if volo.get("price") is not None]
    if not prezzi:
        return None
    
    prezzo_minimo = min(prezzi)
    print(f"Prezzo minimo trovato per {tratta['nome']}: {prezzo_minimo} {tratta['currency']}")
    return prezzo_minimo

def salva_su_notion(tratta_nome, prezzo, valuta):
    """Crea una nuova pagina (riga) nel database Notion."""
    notion = Client(auth=NOTION_TOKEN)
    data_oggi = datetime.now().strftime("%Y-%m-%d")

    properties = {
        "Data": {"date": {"start": data_oggi}},
        "Tratta": {"rich_text": [{"text": {"content": tratta_nome}}]},
        "Prezzo": {"number": prezzo},
    }

    try:
        notion.pages.create(
            parent={"database_id": NOTION_DATABASE_ID},
            properties=properties
        )
        print(f"Dati per {tratta_nome} salvati su Notion.")
    except Exception as e:
        print(f"Errore durante il salvataggio su Notion: {e}")

def invia_messaggio_telegram(messaggio):
    """Invia un messaggio tramite il bot Telegram."""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": messaggio,
        "parse_mode": "Markdown"
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        print("Notifica Telegram inviata con successo.")
    except Exception as e:
        print(f"Errore durante l'invio del messaggio Telegram: {e}")

# ==========================================
# ESECUZIONE PRINCIPALE
# ==========================================
def main():
    print("Avvio del bot di monitoraggio voli...")
    riepilogo_messaggi = ["✈️ *Riepilogo Prezzi Voli di Oggi* ✈️\n"]

    for tratta in TRATTE_DA_MONITORARE:
        prezzo = cerca_prezzo_volo(tratta)
        
        if prezzo is not None:
            salva_su_notion(tratta["nome"], prezzo, tratta["currency"])
            riepilogo_messaggi.append(
                f"• *{tratta['nome']}*: {prezzo} {tratta['currency']}"
            )
        else:
            riepilogo_messaggi.append(
                f"• *{tratta['nome']}*: Nessun prezzo trovato."
            )

    # Invia un unico messaggio di riepilogo su Telegram
    messaggio_finale = "\n".join(riepilogo_messaggi)
    invia_messaggio_telegram(messaggio_finale)
    print("Esecuzione terminata.")

if __name__ == "__main__":
    main()

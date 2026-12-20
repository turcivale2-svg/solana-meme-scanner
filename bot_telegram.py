

import os
import json
import requests
from datetime import datetime, timezone

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

API = "https://api.geckoterminal.com/api/v2"
STATE_FILE = "seen_pools.json"

MIN_LIQUIDITY = 10000
MAX_AGE_HOURS = 24

def invia(messaggio):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={
        "chat_id": CHAT_ID,
        "text": messaggio,
        "disable_web_page_preview": True
    }, timeout=20).raise_for_status()

def carica_stato():
    try:
        with open(STATE_FILE, "r") as f:
            return set(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()

def salva_stato(visti):
    with open(STATE_FILE, "w") as f:
        json.dump(sorted(visti), f)

def scanner():
    visti = carica_stato()

    url = f"{API}/networks/solana/new_pools"
    risposta = requests.get(
        url,
        params={"include": "base_token,quote_token,dex"},
        headers={"Accept": "application/json"},
        timeout=30
    )
    risposta.raise_for_status()
    dati = risposta.json()

    inclusi = {
        x["id"]: x.get("attributes", {})
        for x in dati.get("included", [])
    }

    stabili = {
        "So11111111111111111111111111111111111111112",
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
        "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
    }

    nuovi = 0

    for pool in dati.get("data", []):
        attr = pool.get("attributes", {})
        rel = pool.get("relationships", {})

        pool_id = pool.get("id")
        if not pool_id or pool_id in visti:
            continue

        base_id = (
            rel.get("base_token", {}).get("data", {}).get("id")
        )
        quote_id = (
            rel.get("quote_token", {}).get("data", {}).get("id")
        )

        if not base_id or not quote_id:
            continue

        quote_address = quote_id.split("_")[-1]
        if quote_address not in stabili:
            continue

        liquidita = float(attr.get("reserve_in_usd") or 0)

        if liquidita < MIN_LIQUIDITY:
            continue

        creazione = attr.get("pool_created_at")
        if not creazione:
            continue

        try:
            data_pool = datetime.fromisoformat(
                creazione.replace("Z", "+00:00")
            )
            eta = (
                datetime.now(timezone.utc) - data_pool
            ).total_seconds() / 3600
        except ValueError:
            continue

        if eta < 0 or eta > MAX_AGE_HOURS:
            continue

        token = inclusi.get(base_id, {})
        nome = token.get("name", "Sconosciuto")
        simbolo = token.get("symbol", "???")
        indirizzo = base_id.split("_")[-1]

        messaggio = (
            "🚨 NUOVA POOL SOLANA\n\n"
            f"Token: {nome} ({simbolo})\n"
            f"Liquidità: ${liquidita:,.0f}\n"
            f"Età pool: {eta:.1f} ore\n\n"
            f"Indirizzo:\n{indirizzo}\n\n"
            f"https://dexscreener.com/solana/{pool_id.split('_')[-1]}\n\n"
            "⚠️ Segnalazione automatica: non è una garanzia "
            "di sicurezza o redditività."
        )

        invia(messaggio)
        visti.add(pool_id)
        nuovi += 1

    salva_stato(visti)
    print(f"Scanner completato. Nuove segnalazioni: {nuovi}")

if __name__ == "__main__":
    scanner()

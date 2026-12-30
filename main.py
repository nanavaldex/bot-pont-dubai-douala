import requests, os

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

CROSS_XAF_PER_AED = 158.0
CAPITAL_AED = 500.0
MIN_GAIN_AED = 10.0

def get_price(fiat, trade_type, keyword):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    payload = {
        "asset": "USDT",
        "fiat": fiat,
        "tradeType": trade_type,
        "page": 1, "rows": 20,
        "payTypes": [],
        "publisherType": None
    }
    r = requests.post(url, json=payload, timeout=20)
    data = r.json().get("data", [])
    # On cherche seulement celui qui accepte TON moyen de paiement
    for item in data:
        adv = item["adv"]
        methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
        # Si le vendeur a Aani ou MoMo
        if any(keyword in m for m in methods):
            nick = item.get("advertiser", {}).get("nickName", "?")
            pays = ", ".join([m.get("identifier","?") for m in adv.get("tradeMethods", [])])
            return float(adv["price"]), nick, pays
    return None, None, None

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"})

def main():
    # Aani a Dubai, MoMo a Douala
    buy_aed, seller, pay_buy = get_price("AED", "BUY", "aani")
    sell_xaf, buyer, pay_sell = get_price("XAF", "SELL", "momo")

    if not buy_aed or not sell_xaf:
        print("Pas de prix trouve avec Aani / MoMo")
        return

    usdt_amount = CAPITAL_AED / buy_aed
    xaf_recu = usdt_amount * sell_xaf
    valeur_en_aed = xaf_recu / CROSS_XAF_PER_AED
    gain = valeur_en_aed - CAPITAL_AED

    print(f"Achat: {buy_aed} AED via {pay_buy} | Vente: {sell_xaf} XAF via {pay_sell} | Gain: {gain:.2f} AED")

    if gain >= MIN_GAIN_AED:
        msg = (
            f"🌉 <b>PONT DUBAI - DOUALA</b>\n\n"
            f"🛒 Achete USDT a <b>{buy_aed} AED</b> chez {seller}\n"
            f"💳 Tu payes avec : <b>{pay_buy}</b>\n\n"
            f"💰 Revends USDT a <b>{sell_xaf} XAF</b> chez {buyer}\n"
            f"📱 Tu recois avec : <b>{pay_sell}</b>\n\n"
            f"Avec {CAPITAL_AED:.0f} AED -> tu recois {xaf_recu:,.0f} XAF\n"
            f"✅ Gain estime : <b>+{gain:.2f} AED</b>"
        )
        send(msg)
    else:
        print("Pas assez rentable, pas d'alerte")

if __name__ == "__main__":
    main()

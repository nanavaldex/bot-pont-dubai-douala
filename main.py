import requests, os

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

CROSS_XAF_PER_AED = 158.0
CAPITAL_AED = 500.0
MIN_GAIN_AED = 10.0

def get_p2p_price(fiat, trade_type, pay_types):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    for tries in [pay_types, []]:
        payload = {
            "asset": "USDT",
            "fiat": fiat,
            "tradeType": trade_type,
            "page": 1, "rows": 5,
            "payTypes": tries,
            "publisherType": None
        }
        r = requests.post(url, json=payload, timeout=20)
        data = r.json().get("data", [])
        if data:
            item = data[0]
            adv = item["adv"]
            nick = item.get("advertiser", {}).get("nickName", "?")
            return float(adv["price"]), nick
    return None, None

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"})

def main():
    buy_aed, seller = get_p2p_price("AED", "BUY", [])
    sell_xaf, buyer = get_p2p_price("XAF", "SELL", ["MTNMoMo"])

    if not buy_aed or not sell_xaf:
        print("Pas de prix trouve")
        return

    usdt_amount = CAPITAL_AED / buy_aed
    xaf_recu = usdt_amount * sell_xaf
    valeur_en_aed = xaf_recu / CROSS_XAF_PER_AED
    gain = valeur_en_aed - CAPITAL_AED

    print(f"Achat: {buy_aed} AED | Vente: {sell_xaf} XAF | Gain: {gain:.2f} AED")

    if gain >= MIN_GAIN_AED:
        msg = (
            f"🌉 <b>PONT DUBAI - DOUALA</b>\n\n"
            f"🛒 Achete USDT a <b>{buy_aed} AED</b> chez {seller}\n"
            f"💰 Revends USDT a <b>{sell_xaf} XAF</b> chez {buyer}\n\n"
            f"Avec {CAPITAL_AED:.0f} AED -> tu recois {xaf_recu:,.0f} XAF\n"
            f"✅ Gain estime : <b>+{gain:.2f} AED</b>"
        )
        send(msg)
    else:
        print("Pas assez rentable, pas d'alerte")

if __name__ == "__main__":
    main()

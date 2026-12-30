import requests, os

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

CROSS_XAF_PER_AED = 158.0
CAPITAL_AED = 500.0
MIN_GAIN_AED = 10.0

def get_price(fiat, trade_type, keyword, montant_a_verifier):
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
    for item in data:
        adv = item["adv"]
        methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
        if not any(keyword in m for m in methods):
            continue
        min_lim = float(adv.get("minSingleTransAmount", 0))
        max_lim = float(adv.get("maxSingleTransAmount", 0))
        if not (min_lim <= montant_a_verifier <= max_lim):
            continue
        nick = item.get("advertiser", {}).get("nickName", "?")
        pays = ", ".join([m.get("identifier","?") for m in adv.get("tradeMethods", [])])
        return float(adv["price"]), nick, pays, min_lim, max_lim
    return None, None, None, None, None

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"})

def main():
    buy_aed, seller, pay_buy, min1, max1 = get_price("AED", "BUY", "aani", CAPITAL_AED)
    if not buy_aed:
        print("Pas de vendeur Aani pour 500 AED")
        return
    usdt_amount = CAPITAL_AED / buy_aed
    sell_xaf, buyer, pay_sell, min2, max2 = get_price("XAF", "SELL", "momo", usdt_amount * 650)
    if not sell_xaf:
        print("Pas d'acheteur MoMo pour ce montant")
        return
    xaf_recu = usdt_amount * sell_xaf
    valeur_en_aed = xaf_recu / CROSS_XAF_PER_AED
    gain = valeur_en_aed - CAPITAL_AED
    print(f"Achat: {buy_aed} AED Limit {min1}-{max1} | Vente: {sell_xaf} XAF Limit {min2}-{max2} | Gain: {gain:.2f} AED")
    if gain >= MIN_GAIN_AED:
        msg = (
            f"🌉 <b>PONT 500 - 500 AED OK</b>\n\n"
            f"🛒 Achete USDT a <b>{buy_aed} AED</b> chez {seller}\n"
            f"💳 Aani | Limit: {min1:.0f} - {max1:.0f} AED ✅ Ton 500 passe\n\n"
            f"💰 Revends a <b>{sell_xaf} XAF</b> chez {buyer}\n"
            f"📱 MoMo | Limit: {min2:.0f} - {max2:.0f} XAF ✅\n\n"
            f"Avec {CAPITAL_AED:.0f} AED -> {xaf_recu:,.0f} XAF\n"
            f"✅ Gain : <b>+{gain:.2f} AED</b>"
        )
        send(msg)
    else:
        print("Pas assez rentable")

if __name__ == "__main__":
    main()

import requests, os

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

CROSS_XAF_PER_AED = 158.0
MONTANTS = [100.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0, 800.0, 900.0, 1000.0]

def get_price(fiat, trade_type, keyword, montant_a_verifier):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    for page in [1, 2, 3]:
        payload = {
            "asset": "USDT",
            "fiat": fiat,
            "tradeType": trade_type,
            "page": page, "rows": 20,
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
    deja_envoye = set()
    for CAPITAL_AED in MONTANTS:
        # Gain minimum selon le montant
        MIN_GAIN_AED = 5.0 if CAPITAL_AED <= 300 else 10.0
        buy_aed, seller, pay_buy, min1, max1 = get_price("AED", "BUY", "aani", CAPITAL_AED)
        if not buy_aed:
            print(f"Pas de vendeur Aani pour {CAPITAL_AED:.0f} AED")
            continue
        if seller in deja_envoye:
            continue
        usdt_amount = CAPITAL_AED / buy_aed
        sell_xaf, buyer, pay_sell, min2, max2 = get_price("XAF", "SELL", "momo", usdt_amount * 650)
        if not sell_xaf:
            print(f"Pas d'acheteur MoMo pour {CAPITAL_AED:.0f} AED")
            continue
        xaf_recu = usdt_amount * sell_xaf
        valeur_en_aed = xaf_recu / CROSS_XAF_PER_AED
        gain = valeur_en_aed - CAPITAL_AED
        print(f"[{CAPITAL_AED:.0f}] Achat: {buy_aed} AED chez {seller} | Gain: {gain:.2f} AED (min {MIN_GAIN_AED})")
        if gain >= MIN_GAIN_AED:
            msg = (
                f"🌉 <b>PONT - {CAPITAL_AED:.0f} AED OK</b>\n\n"
                f"🛒 Achete USDT a <b>{buy_aed} AED</b> chez {seller}\n"
                f"💳 Aani | Limit: {min1:.0f} - {max1:.0f} AED ✅\n\n"
                f"💰 Revends a <b>{sell_xaf} XAF</b> chez {buyer}\n"
                f"📱 MoMo | Limit: {min2:.0f} - {max2:.0f} XAF ✅\n\n"
                f"Avec {CAPITAL_AED:.0f} AED -> {xaf_recu:,.0f} XAF\n"
                f"✅ Gain : <b>+{gain:.2f} AED</b>"
            )
            send(msg)
            deja_envoye.add(seller)

if __name__ == "__main__":
    main()

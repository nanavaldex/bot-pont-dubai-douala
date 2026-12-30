import requests, os

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

CROSS_XAF_PER_AED = 158.0
MONTANTS = [100.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0, 800.0, 900.0, 1000.0]
FRAIS_AANI = 2.0

def get_price(fiat, trade_type, keyword, montant_a_verifier, require_flot=False):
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

            # --- FILTRE VERT / ROUGE UNIQUEMENT, PAS DE GRIS "Limité" ---
            # 1. Si Binance dit que ce n'est pas tradable, on saute
            if adv.get("isTradable") == False:
                continue
            # 2. Si le vendeur demande du BTC en position, on saute -> c'était le cas de Gin_ng qui demandait 1 BTC
            try:
                btc_limit = float(adv.get("buyerBtcPositionLimit", 0) or 0)
            except:
                btc_limit = 0
            if btc_limit > 0:
                continue
            # 3. Si il demande un KYC trop haut ou trop de jours d'ancienneté, on saute aussi
            try:
                kyc_limit = int(adv.get("buyerKycLimit", 0) or 0)
            except:
                kyc_limit = 0
            if kyc_limit > 1:  # 1 = vérification de base, au-dessus c'est trop
                continue
            try:
                reg_days = int(adv.get("buyerRegDaysLimit", 0) or 0)
            except:
                reg_days = 0
            if reg_days > 30:  # Si il demande un compte de plus de 30 jours, on saute
                continue

            methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
            if not any(keyword in m for m in methods):
                continue

            if require_flot:
                remark = ((adv.get("advRemark") or "") + " " + (adv.get("remark") or "")).lower()
                if "flot" not in remark and "float" not in remark:
                    continue

            min_lim = float(adv.get("minSingleTransAmount", 0))
            max_lim = float(adv.get("maxSingleTransAmount", 0))
            if not (min_lim <= montant_a_verifier <= max_lim):
                continue
            nick = item.get("advertiser", {}).get("nickName", "?")
            return float(adv["price"]), nick, min_lim, max_lim
    return None, None, None, None

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"})

def main():
    deja = set()
    for CAPITAL_AED in MONTANTS:
        MIN_GAIN = 5.0 if CAPITAL_AED <= 300 else 10.0

        # ===== SENS 1 : DUBAI -> DOUALA =====
        buy_aed, seller1, min1, max1 = get_price("AED", "BUY", "aani", CAPITAL_AED)
        if buy_aed:
            usdt = (CAPITAL_AED - FRAIS_AANI) / buy_aed
            sell_xaf, buyer1, min2, max2 = get_price("XAF", "SELL", "momo", usdt * 650, require_flot=True)
            is_flot = True
            if not sell_xaf:
                sell_xaf, buyer1, min2, max2 = get_price("XAF", "SELL", "momo", usdt * 650, require_flot=False)
                is_flot = False
            if sell_xaf:
                xaf_recu = usdt * sell_xaf
                gain = (xaf_recu / CROSS_XAF_PER_AED) - CAPITAL_AED
                print(f"[{CAPITAL_AED:.0f}] DUBAI->DOUALA Gain: {gain:.2f} FLOT={is_flot}")
                key = f"1-{seller1}"
                if gain >= MIN_GAIN and key not in deja:
                    flot_txt = "✅ FLOT MTN" if is_flot else "📱 MoMo normal"
                    send(f"🌉 <b>PONT DUBAI -&gt; DOUALA - {CAPITAL_AED:.0f} AED</b>\n\n🛒 Achete a <b>{buy_aed} AED</b> chez {seller1}\n💳 Aani | Limit: {min1:.0f}-{max1:.0f}\n\n💰 Revends a <b>{sell_xaf} XAF</b> chez {buyer1}\n{flot_txt} | Limit: {min2:.0f}-{max2:.0f}\n\nAvec {CAPITAL_AED:.0f} AED - 2 AED frais -> {xaf_recu:,.0f} XAF\n✅ Gain net : <b>+{gain:.2f} AED</b>")
                    deja.add(key)

        # ===== SENS 2 : DOUALA -> DUBAI =====
        CAPITAL_XAF = CAPITAL_AED * CROSS_XAF_PER_AED
        buy_xaf, seller2, min3, max3 = get_price("XAF", "BUY", "momo", CAPITAL_XAF)
        if buy_xaf:
            usdt2 = CAPITAL_XAF / buy_xaf
            sell_aed, buyer2, min4, max4 = get_price("AED", "SELL", "aani", usdt2 * 3.7)
            if sell_aed:
                aed_recu = usdt2 * sell_aed
                gain2 = aed_recu - CAPITAL_AED - FRAIS_AANI
                print(f"[{CAPITAL_AED:.0f}] DOUALA->DUBAI Gain: {gain2:.2f}")
                key2 = f"2-{seller2}"
                if gain2 >= MIN_GAIN and key2 not in deja:
                    send(f"🌉 <b>PONT DOUALA -&gt; DUBAI - {CAPITAL_AED:.0f} AED</b>\n\n🛒 Achete a <b>{buy_xaf} XAF</b> chez {seller2}\n📱 MoMo | Limit: {min3:.0f}-{max3:.0f} XAF\n\n💰 Revends a <b>{sell_aed} AED</b> chez {buyer2}\n💳 Aani | Limit: {min4:.0f}-{max4:.0f} AED\n\nAvec {CAPITAL_XAF:,.0f} XAF -> {aed_recu:.2f} AED\n✅ Gain net : <b>+{gain2:.2f} AED</b>")
                    deja.add(key2)

if __name__ == "__main__":
    main()

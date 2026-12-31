import requests, os, json

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

CROSS_XAF_PER_AED = 158.0
MONTANTS = [100.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0, 800.0, 900.0, 1000.0]
FRAIS_AANI = 2.0

BLACKLIST = {"gin_ng", "coach-odilon-univers"}
AUTRES_PAYS_XAF = ["gabon", "libreville", "congo", "brazzaville", "tchad", "n'djamena", "guinee", "equatoriale", "centrafrique", "centrafricaine", "rca", "malabo", "242", "241", "236", "240"]

def frais_transfert_momo(xaf):
    return 0.002 * xaf + 4

def frais_retrait_momo(xaf):
    if xaf <= 4166:
        return 54.0
    elif xaf <= 333332:
        return 0.01 * xaf + 0.002 * xaf + 4
    else:
        return 4004.0

def has_method(methods, keyword):
    if keyword == "aani":
        return any(m == "aani" for m in methods)
    return any(keyword in m for m in methods)

def is_mauvais_pays_xaf(adv):
    txt = ((adv.get("advRemark") or "") + " " + (adv.get("remark") or "")).lower()
    return any(p in txt for p in AUTRES_PAYS_XAF)

def max_reel(adv, price):
    try: m = float(adv.get("maxSingleTransAmount", 0))
    except: m = 0
    try: dyn = float(adv.get("dynamicMaxSingleTransAmount", 0) or 0)
    except: dyn = 0
    try: stock_usdt = float(adv.get("tradableQuantity", 0) or 0)
    except: stock_usdt = 0
    stock_fiat = stock_usdt * price if stock_usdt > 0 else 999999999
    vals = [v for v in [m, dyn, stock_fiat] if v and v > 0]
    return min(vals) if vals else m

def get_price(fiat, trade_type, keyword, montant_a_verifier, require_flot=False):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    for page in [1, 2, 3]:
        payload = {"asset": "USDT", "fiat": fiat, "tradeType": trade_type, "page": page, "rows": 20, "payTypes": [], "publisherType": None}
        r = requests.post(url, json=payload, timeout=20)
        data = r.json().get("data", [])
        for item in data:
            adv = item["adv"]
            nick = item.get("advertiser", {}).get("nickName", "?")
            if nick.lower().strip() in BLACKLIST: continue
            if float(adv.get("buyerBtcPositionLimit", 0) or 0) > 0: continue
            if int(float(adv.get("buyerKycLimit", 0) or 0)) > 1: continue
            if int(float(adv.get("buyerRegDaysLimit", 0) or 0)) > 30: continue
            if adv.get("isTradable") == False: continue
            if fiat == "XAF" and keyword == "momo" and is_mauvais_pays_xaf(adv): continue
            methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
            if not has_method(methods, keyword): continue
            if require_flot:
                remark = ((adv.get("advRemark") or "") + " " + (adv.get("remark") or "")).lower()
                if "float" not in remark: continue
            price = float(adv["price"])
            min_lim = float(adv.get("minSingleTransAmount", 0))
            max_lim = max_reel(adv, price)
            if not (min_lim <= montant_a_verifier <= max_lim): continue
            return price, nick, min_lim, max_lim
    return None, None, None, None

def best_price_simple(fiat, trade_type, keyword):
    # Sans filtre de montant, sans FLOAT, juste le meilleur prix du marché
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    payload = {"asset": "USDT", "fiat": fiat, "tradeType": trade_type, "page": 1, "rows": 20, "payTypes": [], "publisherType": None}
    r = requests.post(url, json=payload, timeout=20)
    for item in r.json().get("data", []):
        adv = item["adv"]
        nick = item.get("advertiser", {}).get("nickName", "?")
        if nick.lower().strip() in BLACKLIST: continue
        if adv.get("isTradable") == False: continue
        if fiat == "XAF" and keyword == "momo" and is_mauvais_pays_xaf(adv): continue
        methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
        if not has_method(methods, keyword): continue
        return float(adv["price"]), nick
    return None, None

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"})

def sauver_pont(sens, capital, vendeur, acheteur, montant_vendeur, montant_acheteur, prix_vendeur, prix_acheteur, is_flot=True):
    try:
        with open("ponts.json") as f: ponts = json.load(f)
    except: ponts = []
    ponts = [p for p in ponts if not (p["sens"] == sens and p["capital"] == capital)]
    ponts.append({"sens": sens, "capital": capital, "vendeur": vendeur, "acheteur": acheteur, "montant_vendeur": montant_vendeur, "montant_acheteur": montant_acheteur, "prix_vendeur": prix_vendeur, "prix_acheteur": prix_acheteur, "is_flot": is_flot})
    with open("ponts.json", "w") as f: json.dump(ponts, f)

def main():
    # 1. MEILLEUR PRIX DU MARCHE - toujours envoyé, même si pas de pont rentable
    best_buy_aed, nick_buy_aed = best_price_simple("AED", "BUY", "aani")
    best_sell_aed, nick_sell_aed = best_price_simple("AED", "SELL", "aani")
    best_buy_xaf, nick_buy_xaf = best_price_simple("XAF", "BUY", "momo")
    best_sell_xaf, nick_sell_xaf = best_price_simple("XAF", "SELL", "momo")
    send(f"📊 <b>MEILLEUR PRIX DU MARCHÉ</b>\n\n🛒 Achat USDT avec AED (Aani) : <b>{best_buy_aed} AED</b> chez {nick_buy_aed}\n💰 Vente USDT contre AED (Aani) : <b>{best_sell_aed} AED</b> chez {nick_sell_aed}\n\n🛒 Achat USDT avec XAF (MoMo Cameroun) : <b>{best_buy_xaf} XAF</b> chez {nick_buy_xaf}\n💰 Vente USDT contre XAF (MoMo Cameroun) : <b>{best_sell_xaf} XAF</b> chez {nick_sell_xaf}")

    # 2. PONTS RENTABLES - comme avant
    deja = set()
    for CAPITAL_AED in MONTANTS:
        MIN_GAIN = 5.0 if CAPITAL_AED <= 300 else 10.0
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
                frais_ret = frais_retrait_momo(xaf_recu)
                frais_trans = frais_transfert_momo(xaf_recu)
                gain_brut = (xaf_recu / CROSS_XAF_PER_AED) - CAPITAL_AED
                gain_retrait = ((xaf_recu - frais_ret) / CROSS_XAF_PER_AED) - CAPITAL_AED
                gain_transfert = ((xaf_recu - frais_trans) / CROSS_XAF_PER_AED) - CAPITAL_AED
                gain = gain_brut
                key = f"1-{seller1}"
                if gain >= MIN_GAIN and key not in deja:
                    flot_txt = "✅ FLOAT MTN" if is_flot else "📱 MoMo normal"
                    send(f"🌉 <b>PONT DUBAI -&gt; DOUALA - {CAPITAL_AED:.0f} AED</b>\n\n🛒 Achete a <b>{buy_aed} AED</b> chez {seller1}\n💳 Aani | Limit: {min1:.0f}-{max1:.0f}\n\n💰 Revends a <b>{sell_xaf} XAF</b> chez {buyer1}\n{flot_txt} | Limit: {min2:.0f}-{max2:.0f}\n\nAvec {CAPITAL_AED:.0f} AED - 2 AED frais -> <b>{usdt:.2f} USDT</b> -> {xaf_recu:,.0f} XAF\n💸 Frais retrait MoMo: {frais_ret:,.0f} XAF\n💸 Frais transfert MoMo: {frais_trans:,.0f} XAF\n✅ Gain si tu ne transfères pas: <b>+{gain_brut:.2f} AED</b>\n✅ Gain net si tu retires: <b>+{gain_retrait:.2f} AED</b>\n✅ Gain net si tu transfères à X: <b>+{gain_transfert:.2f} AED</b>")
                    sauver_pont("DUBAI->DOUALA", CAPITAL_AED, seller1, buyer1, CAPITAL_AED, usdt * 650, buy_aed, sell_xaf, is_flot)
                    deja.add(key)
        CAPITAL_XAF = CAPITAL_AED * CROSS_XAF_PER_AED
        buy_xaf, seller2, min3, max3 = get_price("XAF", "BUY", "momo", CAPITAL_XAF)
        if buy_xaf:
            frais_trans_achat = frais_transfert_momo(CAPITAL_XAF)
            usdt2 = (CAPITAL_XAF - frais_trans_achat) / buy_xaf
            sell_aed, buyer2, min4, max4 = get_price("AED", "SELL", "aani", usdt2 * 3.7)
            if sell_aed:
                aed_recu = usdt2 * sell_aed
                gain2 = aed_recu - CAPITAL_AED - FRAIS_AANI
                key2 = f"2-{seller2}"
                if gain2 >= MIN_GAIN and key2 not in deja:
                    send(f"🌉 <b>PONT DOUALA -&gt; DUBAI - {CAPITAL_AED:.0f} AED</b>\n\n🛒 Achete a <b>{buy_xaf} XAF</b> chez {seller2}\n📱 MoMo | Limit: {min3:.0f}-{max3:.0f} XAF\n\n💰 Revends a <b>{sell_aed} AED</b> chez {buyer2}\n💳 Aani | Limit: {min4:.0f}-{max4:.0f} AED\n\nAvec {CAPITAL_XAF:,.0f} XAF - {frais_trans_achat:,.0f} XAF frais transfert MoMo -> <b>{usdt2:.2f} USDT</b> -> {aed_recu:.2f} AED\n✅ Gain net : <b>+{gain2:.2f} AED</b>")
                    sauver_pont("DOUALA->DUBAI", CAPITAL_AED, seller2, buyer2, CAPITAL_XAF, usdt2 * 3.7, buy_xaf, sell_aed, True)
                    deja.add(key2)

if __name__ == "__main__":
    main()

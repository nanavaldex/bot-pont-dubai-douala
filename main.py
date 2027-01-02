import requests, os, json

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

CROSS_XAF_PER_AED = 158.0
MONTANTS = [100.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0, 800.0, 900.0, 1000.0]
FRAIS_AANI = 2.0

BLACKLIST = {
    "gin_ng",
    "coach-odilon-univers",
    "congo_capital"
}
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
    if keyword == "momo":
        noms_mtn = ["momo", "mtn", "mobilemoney", "mobile money"]
        for m in methods:
            for n in noms_mtn:
                if n in m:
                    return True
        return False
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

def top3_marche(fiat, trade_type, keyword):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    liste = []
    for page in [1, 2, 3, 4, 5]:
        payload = {"asset": "USDT", "fiat": fiat, "tradeType": trade_type, "page": page, "rows": 20, "payTypes": [], "publisherType": None}
        try:
            r = requests.post(url, json=payload, timeout=20)
            data = r.json().get("data", [])
        except:
            continue
        for item in data:
            adv = item["adv"]
            nick = item.get("advertiser", {}).get("nickName", "?")
            if nick.lower().strip() in BLACKLIST: continue
            if adv.get("isTradable") == False: continue
            if fiat == "XAF" and keyword == "momo" and is_mauvais_pays_xaf(adv): continue
            methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
            if not has_method(methods, keyword): continue
            price = float(adv["price"])
            min_lim = float(adv.get("minSingleTransAmount", 0))
            max_lim = max_reel(adv, price)
            liste.append((price, nick, min_lim, max_lim))
    if trade_type == "BUY":
        liste = sorted(liste, key=lambda x: x[0])
    else:
        liste = sorted(liste, key=lambda x: x[0], reverse=True)
    return liste[:3]

def format_top3(liste, devise):
    if not liste:
        return "Aucun vendeur trouvé"
    lignes = []
    for i, (p, nick, mn, mx) in enumerate(liste, 1):
        lignes.append(f"{i}. <b>{p} {devise}</b> chez {nick} | {mn:.0f}-{mx:.0f}")
    return "\n".join(lignes)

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
    b_buy_aed = top3_marche("AED", "BUY", "aani")
    b_sell_aed = top3_marche("AED", "SELL", "aani")
    b_buy_xaf = top3_marche("XAF", "BUY", "momo")
    b_sell_xaf = top3_marche("XAF", "SELL", "momo")
    meilleurs = []
    for p, nick, mn, mx in b_buy_aed:
        meilleurs.append({"fiat": "AED", "trade_type": "BUY", "keyword": "aani", "nick": nick, "prix": p, "min": mn, "max": mx})
    for p, nick, mn, mx in b_sell_aed:
        meilleurs.append({"fiat": "AED", "trade_type": "SELL", "keyword": "aani", "nick": nick, "prix": p, "min": mn, "max": mx})
    for p, nick, mn, mx in b_buy_xaf:
        meilleurs.append({"fiat": "XAF", "trade_type": "BUY", "keyword": "momo", "nick": nick, "prix": p, "min": mn, "max": mx})
    for p, nick, mn, mx in b_sell_xaf:
        meilleurs.append({"fiat": "XAF", "trade_type": "SELL", "keyword": "momo", "nick": nick, "prix": p, "min": mn, "max": mx})
    with open("meilleurs.json", "w") as f: json.dump(meilleurs, f)
    send(f"📊 <b>MEILLEUR PRIX DU MARCHÉ - TOP 3 - DES DEUX CÔTÉS</b>\n\n🛒 <b>Achat USDT avec AED (Aani) :</b>\n{format_top3(b_buy_aed, 'AED')}\n\n💰 <b>Vente USDT contre AED (Aani) :</b>\n{format_top3(b_sell_aed, 'AED')}\n\n🛒 <b>Achat USDT avec XAF (MoMo Cameroun) :</b>\n{format_top3(b_buy_xaf, 'XAF')}\n\n💰 <b>Vente USDT contre XAF (MoMo Cameroun) :</b>\n{format_top3(b_sell_xaf, 'XAF')}")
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
                key = f"1-{seller1}-{CAPITAL_AED}-{buyer1}"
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
                key2 = f"2-{seller2}-{CAPITAL_AED}-{buyer2}"
                if gain2 >= MIN_GAIN and key2 not in deja:
                    send(f"🌉 <b>PONT DOUALA -&gt; DUBAI - {CAPITAL_AED:.0f} AED</b>\n\n🛒 Achete a <b>{buy_xaf} XAF</b> chez {seller2}\n📱 MoMo | Limit: {min3:.0f}-{max3:.0f} XAF\n\n💰 Revends a <b>{sell_aed} AED</b> chez {buyer2}\n💳 Aani | Limit: {min4:.0f}-{max4:.0f} AED\n\nAvec {CAPITAL_XAF:,.0f} XAF - {frais_trans_achat:,.0f} XAF frais transfert MoMo -> <b>{usdt2:.2f} USDT</b> -> {aed_recu:.2f} AED\n✅ Gain net : <b>+{gain2:.2f} AED</b>")
                    sauver_pont("DOUALA->DUBAI", CAPITAL_AED, seller2, buyer2, CAPITAL_XAF, usdt2 * 3.7, buy_xaf, sell_aed, True)
                    deja.add(key2)

if __name__ == "__main__":
    main()

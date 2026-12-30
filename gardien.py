import requests, os, json, time

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"})

def annonce_existe(fiat, trade_type, keyword, nick_a_chercher, montant):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    for page in [1, 2, 3]:
        payload = {"asset": "USDT", "fiat": fiat, "tradeType": trade_type, "page": page, "rows": 20, "payTypes": [], "publisherType": None}
        try:
            r = requests.post(url, json=payload, timeout=20)
            data = r.json().get("data", [])
        except:
            continue
        for item in data:
            adv = item["adv"]
            nick = item.get("advertiser", {}).get("nickName", "?")
            if nick.lower().strip() != nick_a_chercher.lower().strip():
                continue
            methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
            if not any(keyword in m for m in methods):
                continue
            min_lim = float(adv.get("minSingleTransAmount", 0))
            max_lim = float(adv.get("maxSingleTransAmount", 0))
            if min_lim <= montant <= max_lim and adv.get("isTradable") != False:
                return True, float(adv["price"])
    return False, None

def trouver_remplacant(fiat, trade_type, keyword, montant, ancien_nick):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    for page in [1, 2, 3]:
        payload = {"asset": "USDT", "fiat": fiat, "tradeType": trade_type, "page": page, "rows": 20, "payTypes": [], "publisherType": None}
        try:
            r = requests.post(url, json=payload, timeout=20)
            data = r.json().get("data", [])
        except:
            continue
        for item in data:
            adv = item["adv"]
            nick = item.get("advertiser", {}).get("nickName", "?")
            if nick.lower().strip() == ancien_nick.lower().strip():
                continue
            if float(adv.get("buyerBtcPositionLimit", 0) or 0) > 0: continue
            if int(float(adv.get("buyerKycLimit", 0) or 0)) > 1: continue
            if int(float(adv.get("buyerRegDaysLimit", 0) or 0)) > 30: continue
            if adv.get("isTradable") == False: continue
            if nick.lower().strip() == "gin_ng": continue
            methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
            if not any(keyword in m for m in methods): continue
            min_lim = float(adv.get("minSingleTransAmount", 0))
            max_lim = float(adv.get("maxSingleTransAmount", 0))
            if not (min_lim <= montant <= max_lim): continue
            return nick, float(adv["price"])
    return None, None

print("GARDIEN DEMARRE - je surveille les ponts...")
while True:
    try:
        with open("ponts.json") as f:
            ponts = json.load(f)
    except:
        ponts = []
    for pont in ponts:
        sens = pont["sens"]
        is_dubai_douala = "DUBAI->" in sens
        fiat_v = "AED" if is_dubai_douala else "XAF"
        key_v = "aani" if is_dubai_douala else "momo"
        fiat_a = "XAF" if is_dubai_douala else "AED"
        key_a = "momo" if is_dubai_douala else "aani"
        vendeur_ok, _ = annonce_existe(fiat_v, "BUY", key_v, pont["vendeur"], pont["montant_vendeur"])
        acheteur_ok, _ = annonce_existe(fiat_a, "SELL", key_a, pont["acheteur"], pont["montant_acheteur"])
        if not vendeur_ok:
            nouveau, prix = trouver_remplacant(fiat_v, "BUY", key_v, pont["montant_vendeur"], pont["vendeur"])
            if nouveau:
                send(f"🚨 <b>GARDIEN - {sens} - {pont['capital']:.0f} AED</b>\n\n❌ {pont['vendeur']} a fermé son annonce, laisse-le.\n✅ {pont['acheteur']} est encore là.\n\n🔄 <b>Nouveau pont réparé :</b>\n🛒 Achète chez <b>{nouveau} à {prix}</b>\n💰 Vends toujours chez {pont['acheteur']}\n\nLe pont est encore debout, tu peux trader.")
                pont["vendeur"] = nouveau
            else:
                send(f"🚨 <b>GARDIEN - {sens}</b>\n\n❌ {pont['vendeur']} a fermé, pas de remplaçant pour l'instant. {pont['acheteur']} est encore là, j'attends.")
        if not acheteur_ok:
            nouveau2, prix2 = trouver_remplacant(fiat_a, "SELL", key_a, pont["montant_acheteur"], pont["acheteur"])
            if nouveau2:
                send(f"🚨 <b>GARDIEN - {sens} - {pont['capital']:.0f} AED</b>\n\n❌ {pont['acheteur']} a fermé son annonce, laisse-le.\n✅ {pont['vendeur']} est encore là.\n\n🔄 <b>Nouveau pont réparé :</b>\n🛒 Achète toujours chez {pont['vendeur']}\n💰 Vends chez <b>{nouveau2} à {prix2}</b>")
                pont["acheteur"] = nouveau2
    with open("ponts.json", "w") as f:
        json.dump(ponts, f)
    time.sleep(120)

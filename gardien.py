import requests, os, json

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"})

def has_method(methods, keyword):
    if keyword == "aani":
        return any(m == "aani" for m in methods)
    return any(keyword in m for m in methods)

def get_price(fiat, trade_type, keyword, montant, require_flot=False):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    for page in [1, 2, 3]:
        payload = {"asset": "USDT", "fiat": fiat, "tradeType": trade_type, "page": page, "rows": 20, "payTypes": [], "publisherType": None}
        r = requests.post(url, json=payload, timeout=20)
        for item in r.json().get("data", []):
            adv = item["adv"]
            nick = item.get("advertiser", {}).get("nickName", "?")
            if float(adv.get("buyerBtcPositionLimit", 0) or 0) > 0: continue
            if int(float(adv.get("buyerKycLimit", 0) or 0)) > 1: continue
            if int(float(adv.get("buyerRegDaysLimit", 0) or 0)) > 30: continue
            if adv.get("isTradable") == False: continue
            if nick.lower().strip() == "gin_ng": continue
            methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
            if not has_method(methods, keyword): continue
            if require_flot:
                remark = ((adv.get("advRemark") or "") + " " + (adv.get("remark") or "")).lower()
                if "float" not in remark: continue
            min_lim = float(adv.get("minSingleTransAmount", 0))
            max_lim = float(adv.get("maxSingleTransAmount", 0))
            if not (min_lim <= montant <= max_lim): continue
            return float(adv["price"]), nick
    return None, None

def nick_info(fiat, trade_type, keyword, montant, nick_cherche, require_flot=False):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    for page in [1, 2, 3]:
        payload = {"asset": "USDT", "fiat": fiat, "tradeType": trade_type, "page": page, "rows": 20, "payTypes": [], "publisherType": None}
        r = requests.post(url, json=payload, timeout=20)
        for item in r.json().get("data", []):
            adv = item["adv"]
            nick = item.get("advertiser", {}).get("nickName", "?")
            if nick != nick_cherche: continue
            if float(adv.get("buyerBtcPositionLimit", 0) or 0) > 0: continue
            if int(float(adv.get("buyerKycLimit", 0) or 0)) > 1: continue
            if int(float(adv.get("buyerRegDaysLimit", 0) or 0)) > 30: continue
            if adv.get("isTradable") == False: continue
            if nick.lower().strip() == "gin_ng": continue
            methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
            if not has_method(methods, keyword): continue
            if require_flot:
                remark = ((adv.get("advRemark") or "") + " " + (adv.get("remark") or "")).lower()
                if "float" not in remark: continue
            min_lim = float(adv.get("minSingleTransAmount", 0))
            max_lim = float(adv.get("maxSingleTransAmount", 0))
            if not (min_lim <= montant <= max_lim): continue
            return True, float(adv["price"])
    return False, None

def main():
    try:
        with open("ponts.json") as f: ponts = json.load(f)
    except:
        print("pas de ponts.json"); return
    nouveaux = []
    for p in ponts:
        sens = p["sens"]; capital = float(p["capital"])
        vendeur = p["vendeur"]; acheteur = p["acheteur"]
        is_flot_pont = p.get("is_flot", True)
        deja_alerte = p.get("alerte_envoyee", False)
        float_txt = "FLOAT" if is_flot_pont else "MoMo normal"
        if sens == "DUBAI->DOUALA":
            v_ok, prix_v_now = nick_info("AED", "BUY", "aani", capital, vendeur)
            a_ok, prix_a_now = nick_info("XAF", "SELL", "momo", float(p["montant_acheteur"]), acheteur, require_flot=is_flot_pont)
            if v_ok and a_ok:
                if deja_alerte:
                    send(f"✅ <b>GARDIEN - {capital:.0f} AED - PONT RÉTABLI</b>\n\n✅ {vendeur} a réouvert (Aani).\n✅ {acheteur} est encore là (MoMo {float_txt}).\n\nLe pont est à nouveau bon, tu peux y retourner.")
                # Verif prix a bouge
                ancien_pv = p.get("prix_vendeur")
                ancien_pa = p.get("prix_acheteur")
                if ancien_pv and abs(prix_v_now - float(ancien_pv)) > 0.001:
                    send(f"⚠️ <b>GARDIEN - {capital:.0f} AED - PRIX A BOUGÉ</b>\n\n🛒 {vendeur} (Aani) : {float(ancien_pv)} -> {prix_v_now} AED\n💰 {acheteur} est toujours à {prix_a_now} XAF\n\nVérifie ton gain avant d'acheter, le prix a changé !")
                if ancien_pa and abs(prix_a_now - float(ancien_pa)) > 0.01:
                    send(f"⚠️ <b>GARDIEN - {capital:.0f} AED - PRIX A BOUGÉ</b>\n\n💰 {acheteur} (MoMo {float_txt}) : {float(ancien_pa)} -> {prix_a_now} XAF\n🛒 {vendeur} est toujours à {prix_v_now} AED\n\nVérifie ton gain avant de vendre, le prix a changé !")
                p["prix_vendeur"] = prix_v_now
                p["prix_acheteur"] = prix_a_now
                p["alerte_envoyee"] = False
                nouveaux.append(p); continue
            if not v_ok and not a_ok:
                if not deja_alerte:
                    send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} et {acheteur} ont fermé. Je continue à chercher, j'attends que le bot principal envoie un nouveau pont.")
                p["alerte_envoyee"] = True
                nouveaux.append(p); continue
            if not a_ok:
                prix, new_buyer = get_price("XAF", "SELL", "momo", float(p["montant_acheteur"]), require_flot=is_flot_pont)
                if not prix:
                    if not deja_alerte:
                        send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {acheteur} a fermé.\n✅ {vendeur} est encore là (Aani).\n⏳ Pas de remplaçant MoMo {float_txt} pour l'instant. Je continue à chercher, tant que le bot principal n'a pas envoyé un nouveau pont.")
                    p["alerte_envoyee"] = True
                    nouveaux.append(p); continue
                send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {acheteur} a fermé, laisse-le.\n✅ {vendeur} est encore là.\n\n🔄 <b>Nouveau pont réparé - MoMo {float_txt} uniquement :</b>\nAchète toujours chez {vendeur} (Aani)\nVends chez {new_buyer} à {prix} XAF (MoMo {float_txt})")
                p["acheteur"] = new_buyer
                p["prix_acheteur"] = prix
                p["alerte_envoyee"] = False
                nouveaux.append(p); continue
            if not v_ok:
                if not deja_alerte:
                    send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} a fermé.\n✅ {acheteur} est encore là (MoMo {float_txt}).\n⏳ J'attends un nouveau vendeur Aani. Je continue à chercher.")
                p["alerte_envoyee"] = True
                nouveaux.append(p); continue
        else:
            v_ok, prix_v_now = nick_info("XAF", "BUY", "momo", float(p["montant_vendeur"]), vendeur)
            a_ok, prix_a_now = nick_info("AED", "SELL", "aani", float(p["montant_acheteur"]), acheteur)
            if v_ok and a_ok:
                if deja_alerte:
                    send(f"✅ <b>GARDIEN - {capital:.0f} AED - PONT RÉTABLI</b>\n\n✅ {vendeur} a réouvert (MoMo).\n✅ {acheteur} est encore là (Aani).\n\nLe pont est à nouveau bon, tu peux y retourner.")
                ancien_pv = p.get("prix_vendeur")
                ancien_pa = p.get("prix_acheteur")
                if ancien_pv and abs(prix_v_now - float(ancien_pv)) > 0.01:
                    send(f"⚠️ <b>GARDIEN - {capital:.0f} AED - PRIX A BOUGÉ</b>\n\n🛒 {vendeur} (MoMo) : {float(ancien_pv)} -> {prix_v_now} XAF\n💰 {acheteur} est toujours à {prix_a_now} AED\n\nVérifie ton gain avant d'acheter, le prix a changé !")
                if ancien_pa and abs(prix_a_now - float(ancien_pa)) > 0.001:
                    send(f"⚠️ <b>GARDIEN - {capital:.0f} AED - PRIX A BOUGÉ</b>\n\n💰 {acheteur} (Aani) : {float(ancien_pa)} -> {prix_a_now} AED\n🛒 {vendeur} est toujours à {prix_v_now} XAF\n\nVérifie ton gain avant de vendre, le prix a changé !")
                p["prix_vendeur"] = prix_v_now
                p["prix_acheteur"] = prix_a_now
                p["alerte_envoyee"] = False
                nouveaux.append(p); continue
            if not v_ok and not a_ok:
                if not deja_alerte:
                    send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} et {acheteur} ont fermé. Je continue à chercher, j'attends que le bot principal envoie un nouveau pont.")
                p["alerte_envoyee"] = True
                nouveaux.append(p); continue
            if not a_ok:
                prix, new_buyer = get_price("AED", "SELL", "aani", float(p["montant_acheteur"]))
                if not prix:
                    if not deja_alerte:
                        send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {acheteur} a fermé.\n✅ {vendeur} est encore là (MoMo).\n⏳ Pas de remplaçant Aani pour l'instant. Je continue à chercher, tant que le bot principal n'a pas envoyé un nouveau pont.")
                    p["alerte_envoyee"] = True
                    nouveaux.append(p); continue
                send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {acheteur} a fermé, laisse-le.\n✅ {vendeur} est encore là.\n\n🔄 <b>Nouveau pont réparé - Aani uniquement :</b>\nAchète toujours chez {vendeur} (MoMo)\nVends chez {new_buyer} à {prix} AED (Aani)")
                p["acheteur"] = new_buyer
                p["prix_acheteur"] = prix
                p["alerte_envoyee"] = False
                nouveaux.append(p); continue
            if not v_ok:
                if not deja_alerte:
                    send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} a fermé.\n✅ {acheteur} est encore là (Aani).\n⏳ J'attends un nouveau vendeur MoMo. Je continue à chercher.")
                p["alerte_envoyee"] = True
                nouveaux.append(p); continue
    with open("ponts.json", "w") as f: json.dump(nouveaux, f)
    print("GARDIEN FINI - 1 tour fait")

if __name__ == "__main__":
    main()

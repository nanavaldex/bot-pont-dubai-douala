import requests, os, json

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
CROSS_XAF_PER_AED = 158.0
FRAIS_AANI = 2.0

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"})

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
            if nick.lower().strip() in {"gin_ng", "congo_capital"}: continue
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

def nick_info(fiat, trade_type, keyword, nick_cherche):
    url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
    for page in [1, 2, 3, 4, 5]:
        payload = {"asset": "USDT", "fiat": fiat, "tradeType": trade_type, "page": page, "rows": 20, "payTypes": [], "publisherType": None}
        r = requests.post(url, json=payload, timeout=20)
        for item in r.json().get("data", []):
            adv = item["adv"]
            nick = item.get("advertiser", {}).get("nickName", "?")
            if nick != nick_cherche: continue
            if adv.get("isTradable") == False: continue
            methods = [m.get("identifier","").lower() for m in adv.get("tradeMethods", [])]
            if not has_method(methods, keyword): continue
            return True, float(adv["price"])
    return False, None

def nick_info_pont(fiat, trade_type, keyword, montant, nick_cherche, require_flot=False):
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
            if nick.lower().strip() in {"gin_ng", "congo_capital"}: continue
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

def gains_dubai_douala(capital, prix_v, prix_a):
    usdt = (capital - FRAIS_AANI) / prix_v
    xaf = usdt * prix_a
    brut = (xaf / CROSS_XAF_PER_AED) - capital
    retrait = ((xaf - frais_retrait_momo(xaf)) / CROSS_XAF_PER_AED) - capital
    transfert = ((xaf - frais_transfert_momo(xaf)) / CROSS_XAF_PER_AED) - capital
    return xaf, brut, retrait, transfert

def gain_douala_dubai(capital, prix_v, prix_a):
    capital_xaf = capital * CROSS_XAF_PER_AED
    frais_t = frais_transfert_momo(capital_xaf)
    usdt2 = (capital_xaf - frais_t) / prix_v
    aed_recu = usdt2 * prix_a
    gain = aed_recu - capital - FRAIS_AANI
    return aed_recu, gain

def main():
    try:
        with open("meilleurs.json") as f: meilleurs = json.load(f)
    except: meilleurs = []
    nouveaux_meilleurs = []
    deja_meilleurs = set()
    for m in meilleurs:
        nick = m["nick"]; fiat = m["fiat"]; tt = m["trade_type"]; kw = m["keyword"]
        ancien_prix = float(m["prix"])
        deja = m.get("alerte_envoyee", False)
        ok, prix_now = nick_info(fiat, tt, kw, nick)
        if ok:
            if deja:
                send(f"✅ <b>GARDIEN - MEILLEUR PRIX RÉTABLI</b>\n\n✅ {nick} a réouvert ({fiat} {tt} {kw}) à {prix_now}.")
            bouge = (abs(prix_now - ancien_prix) > 0.01 and fiat == "AED") or (abs(prix_now - ancien_prix) > 1.0 and fiat == "XAF")
            cle = f"{nick}-{fiat}-{tt}"
            if bouge and cle not in deja_meilleurs:
                send(f"⚠️ <b>GARDIEN - MEILLEUR PRIX A BOUGÉ</b>\n\n{nick} ({fiat} {tt} {kw}) : {ancien_prix} -> {prix_now}")
                deja_meilleurs.add(cle)
            m["prix"] = prix_now
            m["alerte_envoyee"] = False
            nouveaux_meilleurs.append(m)
        else:
            if not deja:
                send(f"🚨 <b>GARDIEN - MEILLEUR PRIX FERMÉ</b>\n\n❌ {nick} a fermé ({fiat} {tt} {kw} - ancien prix {ancien_prix}).\nIl n'est plus dans le TOP 3, passe au suivant.")
            m["alerte_envoyee"] = True
            nouveaux_meilleurs.append(m)
    with open("meilleurs.json", "w") as f: json.dump(nouveaux_meilleurs, f)
    try:
        with open("ponts.json") as f: ponts = json.load(f)
    except:
        print("pas de ponts.json"); return
    nouveaux = []
    deja_prix_bouge = set()
    for p in ponts:
        sens = p["sens"]; capital = float(p["capital"])
        vendeur = p["vendeur"]; acheteur = p["acheteur"]
        is_flot_pont = p.get("is_flot", True)
        deja_alerte = p.get("alerte_envoyee", False)
        float_txt = "FLOAT" if is_flot_pont else "MoMo normal"
        if sens == "DUBAI->DOUALA":
            v_ok, prix_v_now = nick_info_pont("AED", "BUY", "aani", capital, vendeur)
            a_ok, prix_a_now = nick_info_pont("XAF", "SELL", "momo", float(p["montant_acheteur"]), acheteur, require_flot=is_flot_pont)
            if v_ok and a_ok:
                if deja_alerte:
                    send(f"✅ <b>GARDIEN - {capital:.0f} AED - PONT RÉTABLI</b>\n\n✅ {vendeur} a réouvert (Aani).\n✅ {acheteur} est encore là (MoMo {float_txt}).\n\nLe pont est à nouveau bon, tu peux y retourner.")
                ancien_pv = p.get("prix_vendeur"); ancien_pa = p.get("prix_acheteur")
                a_bouge = (ancien_pv and abs(prix_v_now - float(ancien_pv)) > 0.01) or (ancien_pa and abs(prix_a_now - float(ancien_pa)) > 1.0)
                cle_paire = f"{vendeur}-{acheteur}"
                if a_bouge and cle_paire not in deja_prix_bouge:
                    xaf_now, brut_now, ret_now, trans_now = gains_dubai_douala(capital, prix_v_now, prix_a_now)
                    send(f"⚠️ <b>GARDIEN - PRIX A BOUGÉ - {vendeur} / {acheteur}</b>\n\n🛒 {vendeur} (Aani) : {ancien_pv} -> {prix_v_now} AED\n💰 {acheteur} (MoMo {float_txt}) : {ancien_pa} -> {prix_a_now} XAF\n\nExemple pour {capital:.0f} AED, tu reçois maintenant : {xaf_now:,.0f} XAF\n✅ Nouveau gain : <b>+{brut_now:.2f} AED</b> / retrait +{ret_now:.2f} / transfert +{trans_now:.2f}\n\nVérifie avant d'acheter !")
                    deja_prix_bouge.add(cle_paire)
                p["prix_vendeur"] = prix_v_now; p["prix_acheteur"] = prix_a_now; p["alerte_envoyee"] = False
                nouveaux.append(p); continue
            if not v_ok and not a_ok:
                if not deja_alerte:
                    send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} et {acheteur} ont fermé.")
                p["alerte_envoyee"] = True; nouveaux.append(p); continue
            if not a_ok:
                prix, new_buyer = get_price("XAF", "SELL", "momo", float(p["montant_acheteur"]), require_flot=is_flot_pont)
                if not prix:
                    if not deja_alerte:
                        send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {acheteur} a fermé.\n✅ {vendeur} est encore là (Aani).\n⏳ Pas de remplaçant MoMo {float_txt} pour l'instant.")
                    p["alerte_envoyee"] = True; nouveaux.append(p); continue
                xaf_new, brut_new, ret_new, trans_new = gains_dubai_douala(capital, float(p.get("prix_vendeur") or prix_v_now or 3.72), prix)
                send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {acheteur} a fermé.\n✅ {vendeur} est encore là.\n\n🔄 <b>Nouveau pont réparé :</b>\nVends chez {new_buyer} à {prix} XAF\n✅ Nouveau gain : <b>+{brut_new:.2f} AED</b> / retrait +{ret_new:.2f} / transfert +{trans_new:.2f}")
                p["acheteur"] = new_buyer; p["prix_acheteur"] = prix; p["alerte_envoyee"] = False; nouveaux.append(p); continue
            if not v_ok:
                # FIX: Dubai ferme -> on cherche un autre vendeur Dubai direct, comme pour Cameroun
                prix_v_new, new_seller = get_price("AED", "BUY", "aani", capital)
                if not prix_v_new:
                    if not deja_alerte:
                        send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} a fermé.\n✅ {acheteur} est encore là (MoMo {float_txt}).\n⏳ Pas de remplaçant Aani pour l'instant.")
                    p["alerte_envoyee"] = True; nouveaux.append(p); continue
                xaf_new2, brut_new2, ret_new2, trans_new2 = gains_dubai_douala(capital, prix_v_new, float(p.get("prix_acheteur") or prix_a_now or 640))
                send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} a fermé.\n✅ {acheteur} est encore là.\n\n🔄 <b>Nouveau pont réparé :</b>\nAchète chez {new_seller} à {prix_v_new} AED\n✅ Nouveau gain : <b>+{brut_new2:.2f} AED</b> / retrait +{ret_new2:.2f} / transfert +{trans_new2:.2f}")
                p["vendeur"] = new_seller; p["prix_vendeur"] = prix_v_new; p["alerte_envoyee"] = False; nouveaux.append(p); continue
        else:
            v_ok, prix_v_now = nick_info_pont("XAF", "BUY", "momo", float(p["montant_vendeur"]), vendeur)
            a_ok, prix_a_now = nick_info_pont("AED", "SELL", "aani", float(p["montant_acheteur"]), acheteur)
            if v_ok and a_ok:
                if deja_alerte:
                    send(f"✅ <b>GARDIEN - {capital:.0f} AED - PONT RÉTABLI</b>\n\n✅ {vendeur} a réouvert (MoMo).\n✅ {acheteur} est encore là (Aani).")
                ancien_pv = p.get("prix_vendeur"); ancien_pa = p.get("prix_acheteur")
                a_bouge = (ancien_pv and abs(prix_v_now - float(ancien_pv)) > 1.0) or (ancien_pa and abs(prix_a_now - float(ancien_pa)) > 0.01)
                cle_paire = f"{vendeur}-{acheteur}"
                if a_bouge and cle_paire not in deja_prix_bouge:
                    aed_now, gain_now = gain_douala_dubai(capital, prix_v_now, prix_a_now)
                    send(f"⚠️ <b>GARDIEN - PRIX A BOUGÉ - {vendeur} / {acheteur}</b>\n\n🛒 {vendeur} (MoMo) : {ancien_pv} -> {prix_v_now} XAF\n💰 {acheteur} (Aani) : {ancien_pa} -> {prix_a_now} AED\n\nExemple pour {capital:.0f} AED, tu reçois maintenant : {aed_now:.2f} AED\n✅ Nouveau gain net : <b>+{gain_now:.2f} AED</b>\n\nVérifie avant d'acheter !")
                    deja_prix_bouge.add(cle_paire)
                p["prix_vendeur"] = prix_v_now; p["prix_acheteur"] = prix_a_now; p["alerte_envoyee"] = False
                nouveaux.append(p); continue
            if not v_ok and not a_ok:
                if not deja_alerte:
                    send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} et {acheteur} ont fermé.")
                p["alerte_envoyee"] = True; nouveaux.append(p); continue
            if not a_ok:
                prix, new_buyer = get_price("AED", "SELL", "aani", float(p["montant_acheteur"]))
                if not prix:
                    if not deja_alerte:
                        send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {acheteur} a fermé.\n✅ {vendeur} est encore là (MoMo).")
                    p["alerte_envoyee"] = True; nouveaux.append(p); continue
                _, gain_new = gain_douala_dubai(capital, float(p.get("prix_vendeur") or prix_v_now or 600), prix)
                send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {acheteur} a fermé.\n✅ {vendeur} est encore là.\n\n🔄 <b>Nouveau pont réparé :</b>\nVends chez {new_buyer} à {prix} AED\n✅ Nouveau gain net : <b>+{gain_new:.2f} AED</b>")
                p["acheteur"] = new_buyer; p["prix_acheteur"] = prix; p["alerte_envoyee"] = False; nouveaux.append(p); continue
            if not v_ok:
                # FIX: Cameroun ferme -> on cherche un autre vendeur Cameroun direct, comme pour Dubai
                prix_v_new2, new_seller2 = get_price("XAF", "BUY", "momo", float(p["montant_vendeur"]))
                if not prix_v_new2:
                    if not deja_alerte:
                        send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} a fermé.\n✅ {acheteur} est encore là (Aani).\n⏳ Pas de remplaçant MoMo pour l'instant.")
                    p["alerte_envoyee"] = True; nouveaux.append(p); continue
                _, gain_new2 = gain_douala_dubai(capital, prix_v_new2, float(p.get("prix_acheteur") or prix_a_now or 3.7))
                send(f"🚨 <b>GARDIEN - {capital:.0f} AED</b>\n❌ {vendeur} a fermé.\n✅ {acheteur} est encore là.\n\n🔄 <b>Nouveau pont réparé :</b>\nAchète chez {new_seller2} à {prix_v_new2} XAF\n✅ Nouveau gain net : <b>+{gain_new2:.2f} AED</b>")
                p["vendeur"] = new_seller2; p["prix_vendeur"] = prix_v_new2; p["alerte_envoyee"] = False; nouveaux.append(p); continue
    with open("ponts.json", "w") as f: json.dump(nouveaux, f)
    print("GARDIEN FINI")

if __name__ == "__main__":
    main()

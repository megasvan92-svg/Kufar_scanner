def main():
    urls, models = build_urls(), get_models()
    seen = set(json.load(open("seen_ads.json"))) if os.path.exists("seen_ads.json") else set()
    first, checked = len(seen) < 50, 0

    for u in urls:
        if checked >= MAX_CHECKS or not models:
            break
        try:
            ads = requests.get(u, headers=HEADERS, timeout=10).json().get("ads", [])
        except Exception:
            continue

        for ad in ads:
            ad_id = str(ad.get("ad_id"))
            if not ad_id or ad_id in seen:
                continue
            if first:
                seen.add(ad_id)
                continue
            if checked >= MAX_CHECKS or not models:
                break

            title = ad.get("subject", "Без названия")
            if is_junk_title(title):
                seen.add(ad_id)
                continue

            p_byn = ad.get("price_byn", "0")
            price = f"{int(p_byn)/100:.2f} BYN" if p_byn and p_byn != "0" and p_byn.isdigit() else "Договорная"
            city = next((p["vl"] if isinstance(p.get("vl"), list) and p["vl"] else p.get("vl") for p in ad.get("ad_parameters", []) if p.get("p") in ("area", "region") and p.get("vl")), "РБ")
            link = "https://www." + f"kufar.by/item/{ad_id}"
            desc = get_desc(ad_id)
            photos = [IMG_BASE + i["path"] for i in (ad.get("images") or [])[:3] if isinstance(i, dict) and "path" in i]

            contents = [f"{PROMPT}\n\nЗаголовок: {title}\nЦена: {price}\nГород: {city}\nОписание: {desc or 'Нет'}"]
            for pu in photos:
                r_img = requests.get(pu, timeout=8)
                if r_img.status_code == 200:
                    contents.append(types.Part.from_bytes(data=r_img.content, mime_type="image/jpeg"))

            ans = ask_ai(contents, models)
            if ans:
                seen.add(ad_id)
                checked += 1
                print(f"Ad {ad_id} ({title[:25]}) -> {ans[:30]}", flush=True)
                if "МУСОР" not in ans.upper() and "ЦЕННАЯ НАХОДКА" in ans.upper():
                    first_photo = photos[0] if photos else None
                    send_tg(f"{ans}\n📍 Город: {city}\n🔗 Ссылка: {link}", photo=first_photo)
            time.sleep(1.5)

    with open("seen_ads.json", "w", encoding="utf-8") as f:
        json.dump(list(seen)[-4000:], f, ensure_ascii=False)


if __name__ == "__main__":
    main()

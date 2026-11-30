import os, json, time, random, urllib.parse, requests
from google import genai
from google.genai import types

GEMINI_KEY, TG_TOKEN, TG_CHAT = os.environ["GEMINI_API_KEY"], os.environ["TELEGRAM_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
HEADERS, BASE, AD_DETAIL, IMG_BASE = {"User-Agent": "Mozilla/5.0"}, "https://kufar.by?", "https://kufar.by", "https://kufar.by"
MAX_CHECKS = 25

QUERIES = ["гелиос", "юпитер-9", "рубинар", "зенитар", "мир-20", "мир-10", "зодиак-8", "пеленг", "таир-11", "телемар", "мто-11", "фотоаппарат ссср", "часы ссср", "луч позолот", "луч 2209", "луч 3055", "часы стрела", "часы океан", "штурманские", "восток амфибия", "командирские ссср", "ракета коперник", "ракета 24", "полет де люкс", "слава транзистор", "слава медицинские", "минский фарфор", "мфз", "статуэтка зубр", "неман", "гутное стекло", "урановое стекло", "мурахвер", "мягкова", "лфз", "дулево", "конаково", "зик", "вербилки", "полонное", "фарфор ссср", "елочные игрушки ссср", "ёлочные игрушки ссср", "ватные игрушки", "игрушки на прищепке", "дрезденский картон", "sharp gf", "sharp wq", "sharp vz", "panasonic rx", "national rx", "jvc rc", "магнитола 80", "бриг 001", "барк 001", "корвет", "кумир 001", "одиссей 010", "олимп 00", "электроника 004", "электроника та1", "электроника б1", "арктур 006", "радиодетали", "платы ссср", "значок на винте", "ромб ссср", "отличник ркка", "почетный железнодорожник", "мастер спорта ссср", "ворошиловский стрелок", "осоавиахим", "lego castle", "lego pirates", "lego space", "lego blacktron", "lego 60", "lego 62", "lego 8880", "lego 8480", "lego 8421", "boba fett", "darth revan"]
STOP = ("пластинк", "винил", "кассет", "cd ", "cd(", "cd-", "dvd", "диск", "mp3", "lp.", " lp", "чехол", "стекло защит", "кабель", "зарядн", "наушник", "airpods", "ремешок", "браслет", "mi band", "apple watch", "смарт", "smart", "коробка от", "пустая коробка", "инструкция от", "новодел", "реплика", "муляж", "bluetooth", "блютуз", "jbl ", "яндекс", "алиса", "сабвуфер", "автомагнитол", "силикон", "контейнер", "сковород", "кастрюл", "аналог лего", "совместим с лего", "bela", "lepin", "sluban", "прокат", "аренда", "стол раздвиж")
ALLOW = ("магнитол", "бумбокс", "sharp", "panasonic", "national", "jvc", "б1-01", "корвет-003", "корвет-038", "арктур-006")

PROMPT = """Ты антиквар и перекупщик винтажа в Минске. Оцени заголовок, описание, город и фото.
ГЛАВНОЕ ПРАВИЛО (ВЫГОДА x2): Подходят ТОЛЬКО лоты, где реальная рыночная цена (и в РБ, и в СНГ на Авито/Мешке в BYN) МИНИМУМ В 2 РАЗА ВЫШЕ цены продавца (рынок от 50 BYN) ЛИБО цена «Договорная» / 1–5 BYN. Иначе пиши МУСОР!
КАТЕГОРИИ: 1) Объективы СССР (Гелиос-40/40-2, Юпитер-9 белый 15 леп., Рубинар 100/2, Зенитар 50/1.7 и 50/1.4, Мир-20М/10А, Зодиак-8, Пеленг 8/3.5, Таир-11 белый 20 леп., Телемар-22, МТО-11СА, экспорт Helios/Jupiter/Tair, байонет Н Гелиос-81Н, Киев-10/15, Алмаз, Олимпиада-80); 2) Часы СССР/БССР (Луч 2209 23 камня AU10/AU20, каменный циферблат яшма/малахит/чароит, лунник, Луч-3055, хронографы Стрела 3017, Океан 3133, Штурманские 3133/31659, Восток Амфибия Ушастая, НВЧ-30, Командирские Заказ МО СССР, Ракета Коперник/Балтика/Рекорд/24ч/для слепых, Полет Де Люкс 29 камней, Слава Транзистор/Медицинские); 3) Фарфор/стекло РБ (МФЗ клеймо Минск+зубр или МФЗ, В. Гаврилов, Белорусский танец, Лявониха, Гимнасты, Девочка с куклой, крупные Зубры, Мальчик с собакой, Рыбак, балерины, сервизы с орнаментом; Неман гутное стекло 60-70-х, налепы, венецианская нить, Мурахвер, Мягкова, Раудвеэ, урановое/кобальтовое стекло, анималистика); 4) Фарфор СССР (ЛФЗ клеймо Вне гр./Made in USSR, агитфарфор, сказки Пушкина/Бажова, Народы СССР, Уланова, пионеры, пограничники; Дулево Сотников/Кожин/Малышева: Сокол, Гармонист, Чаепитие, Хозяйка Медной горы, Конь-огонь; Конаково ЗиК, Вербилки, Киев, Полонное 50-60-х); 5) Елочные игрушки (ватные 30-50-х Изокульт/Всекохудожник; стекло на прищепках Чиполлино, Айболит, Салтан, Конёк-Горбунок, Морозко, дирижабли СССР, космонавты, спутники, хоккеисты, кукуруза, самовары; дрезденский картон); 6) Аудио/радио/монеты/иконы (бумбоксы 80-х Sharp GF-777/999/800/909/555/WQ/VZ, Panasonic/National RX-7000/7200/5350/C100, JVC RC-M90, Sony CFS-99, Sanyo, Toshiba; Hi-Fi СССР Бриг-001, Барк-001, Корвет 100У-068С, Кумир-001, Одиссей-010, Олимп-003/004/005, Электроника ТА1-003/004, Союз-110, Маяк-010, Вильма-102/104, Электроника Б1-01, Корвет-003/038, Арктур-006; платы/радиодетали с КМ и золотом, ценные монеты, боны, иконы); 7) Фалеристика ТОЛЬКО тяжелые латунь/томпак на винте с горячей эмалью (ромбы вузов СССР до 1961 г. 15/16 лент, Отличник РККА, Пограничник/Пулеметчик/Танкист/Снайпер, Почетный железнодорожник, Отличник соцсоревнования наркоматов, Мастер спорта СССР номерной, ранний ГТО на цепочке, Альпинист/Турист СССР, ОСОАВИАХИМ, ранний ДОСААФ, МОПР, Ворошиловский стрелок); 8) LEGO раритеты 1978-2008 гг. MISB или комплект с инструкцией (Castle 6080/6085/6086/6074/Forestmen/Wolfpack, Pirates 6285/6286/6277/6276, Space Classic/Blacktron/M-Tron/Ice Planet 2002/928/6989/6983, Star Wars 1999-2008/Cloud City Boba Fett с принтом на руках/Darth Revan/Queen Amidala/джедаи со светящимися мечами, Technic 8880/8480/8421).

Если проходит по выгоде x2, ответь строго по шаблону:
🏺 ЦЕННАЯ НАХОДКА!
Что это: [название, модель, год, клеймо/артикул]
Цена продавца: [цена]
Рынок РБ / СНГ: [диапазон в BYN]
В чем ценность: [редкость и расчет выгоды]
Иначе ответь одним словом: МУСОР"""

client = genai.Client(api_key=GEMINI_KEY, http_options={"api_version": "v1beta", "timeout": 25000})

def main():
    urls = [BASE + "cat=4010&lang=ru&size=20&sort=lst.d"] + [BASE + f"lang=ru&query={urllib.parse.quote(q)}&size=10&sort=lst.d" for q in QUERIES]
    random.shuffle(urls)
    lite, flash = [], []
    try:
        for m in client.models.list():
            n = m.name.replace("models/", "")
            if "generateContent" in (getattr(m, "supported_actions", []) or []) and "flash" in n.lower() and not any(x in n.lower() for x in ("tts", "audio", "live", "image", "video", "embed", "thinking", "transcribe")):
                (lite if "flash-lite" in n.lower() else flash).append(n)
    except Exception: pass
    models = sorted(lite, reverse=True) + sorted(flash, reverse=True) or ["gemini-2.5-flash-lite", "gemini-2.5-flash"]
    seen = set(json.load(open("seen_ads.json"))) if os.path.exists("seen_ads.json") else set()
    first, checked = len(seen) < 50, 0

    for u in urls:
        if checked >= MAX_CHECKS or not models: break
        try: ads = requests.get(u, headers=HEADERS, timeout=10).json().get("ads", [])
        except Exception: continue
        for ad in ads:
            ad_id = str(ad.get("ad_id"))
            if not ad_id or ad_id in seen: continue
            if first: seen.add(ad_id); continue
            if checked >= MAX_CHECKS or not models: break
            title = ad.get("subject", "Без названия")
            if not any(w in title.lower() for w in ALLOW) and any(w in title.lower() for w in STOP): seen.add(ad_id); continue
            p_byn = ad.get("price_byn", "0")
            price = f"{int(p_byn)/100:.2f} BYN" if p_byn and p_byn != "0" and p_byn.isdigit() else "Договорная"
            city = next((p["vl"] if isinstance(p.get("vl"), list) and p["vl"] else p.get("vl") for p in ad.get("ad_parameters", []) if p.get("p") in ("area", "region") and p.get("vl")), "РБ")
            r_d = requests.get(f"{AD_DETAIL}{ad_id}/rendered?lang=ru", headers=HEADERS, timeout=8)
            desc = (r_d.json().get("result", {}).get("body", "") or "").strip()[:1200] if r_d.status_code == 200 else ""
            photos = [IMG_BASE + i["path"] for i in (ad.get("images") or [])[:3] if isinstance(i, dict) and "path" in i]
            contents = [f"{PROMPT}\n\nЗаголовок: {title}\nЦена: {price}\nГород: {city}\nОписание: {desc or 'Нет'}"] + [types.Part.from_bytes(data=r.content, mime_type="image/jpeg") for pu in photos if (r := requests.get(pu, timeout=8)).status_code == 200]
            ans = None
            for m in list(models):
                try: ans = (client.models.generate_content(model=m, contents=contents).text or "").strip(); break
                except Exception as e:
                    if any(k in str(e) for k in ("404", "NOT_FOUND", "429", "RESOURCE_EXHAUSTED")): models.remove(m)
                    time.sleep(1)
            if ans:
                seen.add(ad_id); checked += 1
                print(f"Ad {ad_id} ({title[:25]}) -> {ans[:30]}", flush=True)
                if "МУСОР" not in ans.upper() and "ЦЕННАЯ НАХОДКА" in ans.upper():
                    msg = f"{ans}\n📍 Город: {city}\n🔗 Ссылка: https://kufar.by{ad_id}"
                    base_tg = f"https://telegram.org{TG_TOKEN}"
                    r_tg = requests.post(base_tg + "/sendPhoto", data={"chat_id": TG_CHAT, "photo": photos, "caption": msg[:1024]}, timeout=12) if photos else None
                    if not r_tg or r_tg.status_code != 200: requests.post(base_tg + "/sendMessage", data={"chat_id": TG_CHAT, "text": msg[:4096]}, timeout=12)
            time.sleep(1.5)
    with open("seen_ads.json", "w", encoding="utf-8") as f: json.dump(list(seen)[-4000:], f, ensure_ascii=False)

if __name__ == "__main__": main()

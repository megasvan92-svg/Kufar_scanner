import os, json, time, random, urllib.parse, requests
from google import genai
from google.genai import types

GEMINI_KEY, TG_TOKEN, TG_CHAT = os.environ["GEMINI_API_KEY"], os.environ["TELEGRAM_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
HEADERS, BASE, AD_DETAIL, IMG_BASE = {"User-Agent": "Mozilla/5.0"}, "https://api." + "kufar.by/search-api/v2/search/rendered-paginated?", "https://api." + "kufar.by/search-api/v2/item/", "https://rms." + "kufar.by/v1/gallery/"
MAX_CHECKS, MAX_PRICE = 25, 500

QUERIES = ["carl zeiss", "nikkor", "leica", "canon ef 1200", "angenieux", "мир-1", "гелиос-40", "hasselblad", "nikon sp", "зенит 1952", "фотоаппарат ленинград", "фт-2", "фотоснайпер", "киев-10", "киев-15", "часы стрела", "штурманские", "амфибия нвч", "ушастая амфибия", "полет де люкс", "часы космос", "ракета амфибия", "восток прецизионные", "луч 2209", "луч 3055", "луч однострелочник", "часы минск", "часы вымпел", "часы ссср", "старые часы", "минский фарфор", "мфз", "добрушский фарфор", "дфз", "статуэтка зубр", "статуэтка ссср", "стекло неман", "неманская нить", "сульфидное стекло", "гутное стекло", "урановое стекло", "столле", "борисовский хрусталь", "лфз", "дулево", "конаково", "вербилки", "полонное", "фарфор ссср", "электроника 004", "олимп 005", "союз 110", "ростов 105", "радиола беларусь", "приемник океан", "selena", "радиола ленинград", "акустика кливер", "акустика корвет", "электроника 100ас", "усилитель прибой", "радиодетали", "конденсаторы км", "радиолампы", "платы ссср", "значок на винте", "депутат бсср", "заслуженный бсср", "партизану беларуси", "ромб ссср", "отличник ркка", "почетный сотрудник", "мастер спорта ссср", "чемпион бсср", "ворошиловский стрелок", "осоавиахим", "старая монета", "монета ссср", "царская монета", "икона старая", "на чердаке"]
STOP = ("пластинк", "винил", "кассет", "cd ", "cd(", "cd-", "dvd", "диск", "mp3", "lp.", " lp", "чехол", "стекло защит", "кабель", "зарядн", "наушник", "airpods", "ремешок", "браслет", "mi band", "apple watch", "смарт", "smart", "коробка от", "пустая коробка", "инструкция от", "новодел", "реплика", "муляж", "bluetooth", "блютуз", "jbl ", "яндекс", "алиса", "сабвуфер", "автомагнитол", "силикон", "контейнер", "сковород", "кастрюл", "прокат", "аренда", "стол раздвиж")
ALLOW = ("магнитол", "бумбокс", "sharp", "panasonic", "national", "jvc", "б1-01", "корвет-003", "корвет-038", "арктур-006", "олимп", "электроника", "союз", "ростов")

PROMPT = """Ты антиквар и перекупщик винтажа в Минске. Оцени заголовок, описание, город и фото.
ПРАВИЛО ВЫГОДЫ x2: Подходят ТОЛЬКО лоты, где реальная рыночная цена (и в РБ, и в СНГ на Авито/Мешке в BYN) МИНИМУМ В 2 РАЗА ВЫШЕ цены продавца (рынок от 50 BYN) ЛИБО цена «Договорная» / 1–5 BYN. Иначе пиши МУСОР!
КАТЕГОРИИ: 1) Редкая оптика/камеры (Carl Zeiss Planar 50/0.7, Nikkor 6/2.8, Leica Noctilux 50/1.2, Canon EF 1200/5.6L, Zeiss Apo Sonnar 1700/4, Angenieux 50/1.5 S21, Мир-1А 37/2.8, Гелиос-40 белый М39; Leica 0-Series, Luxus II, Doryu 2-16, Hasselblad 500EL Data, Nikon SP Black, Зенит 1952 ниточный, Ленинград пружинный, ФТ-2, Фотоснайпер ФС-2, Киев-10/15); 2) Часы СССР/БССР (Стрела 3017, Штурманские 1949-53, Амфибия НВЧ-30 Ушастая, Полет Де Люкс 29 камней, Космос, Ракета-Амфибия, Восток Прецизионные 2809; БССР: Луч 2209 ранний 2.9мм цветной/золото, Луч 3055, Луч однострелочник, Заря/Минск 50-х, Вымпел 2209; сохран NOS, Сделано в СССР, ромб М, не котлета, гравировки, документы); 3) Фарфор/стекло РБ (МФЗ 50-60-х, Зубр, Лявониха, Девочка с куклой, Юный хоккеист, Нестерка, Павлинка, нац. блюда, кобальт/люстр, юбилейные вазы; ДФЗ Добруш раннее клеймо зубр, авторские; Телеханы; Неман неманская нить, сульфидно-цинковое Мурахвер/Мягкова, гута, Столле Niemen 1883-1939, урановое стекло; БХЗ накладной хрусталь); 4) Фарфор СССР (ЛФЗ Вне гр./Made in USSR, агитфарфор, сказки Пушкина/Бажова, Народы СССР, Уланова, пионеры, пограничники; Дулево Сотников/Кожин/Малышева: Сокол, Гармонист, Чаепитие, Хозяйка Медной горы, Конь-огонь; Конаково ЗиК, Вербилки, Киев, Полонное 50-60-х); 5) Аудио/радиодетали (Электроника-004, Олимп-005, Союз-110, Ростов-105; радиолы Беларусь-53/57/59, приемники Океан 203-209/Selena, Ленинград-002/006; Кливер/Корвет 150АС/75АС, Электроника 100АС-060, Прибой; радиодетали КМ зеленые/рыжие, желтые разъемы СНП/РППМ/ОНП до 1990, керамика 133/134/565 с золотом, КТ803/904/907/П307-309, ПГ2/ПГ5/ПР2, РЭС-7/8/9/10/22, лампы 6С33С/6Н8С металл/ГМ-70/2А3/300B); 6) Фалеристика СССР/БССР (ТОЛЬКО тяжелый металл томпак/латунь/серебро на винте с горячей эмалью 1920-50-х: Отличники/Ударники наркоматов, пулеметчик/танкист, РККА, Сталинский призыв, Ворошиловский стрелок номерной, довоенные ОСОАВИАХИМ/МОПР/Автодор/ДОСААФ; Депутат ВС БССР серебро, Заслуженный БССР, Партизану Беларуси, служебные КГБ/МВД/Прокуратуры/Таможни, Мастер спорта СССР номерной серебро, Чемпион СССР/БССР до 60-х, космос/авиация 1957-65 тяжелые, серебряные ромбы ВУЗов 40-50-х); 7) Монеты, боны, иконы (серебро/золото Российской империи, серебряные полтинники/рубли СССР 1921-1927 и редкие погодовки до 1958 г., монеты ВКЛ/Речи Посполитой, серебро/золото НБ РБ в капсулах, царские/ранние советские боны, дореволюционные писаные иконы и медно-литая пластика).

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
            val = int(p_byn) / 100 if p_byn and p_byn != "0" and p_byn.isdigit() else 0
            if val > MAX_PRICE: seen.add(ad_id); continue
            price = f"{val:.2f} BYN" if val > 0 else "Договорная"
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
                    msg = f"{ans}\n📍 Город: {city}\n🔗 Ссылка: https://www." + f"kufar.by/item/{ad_id}"
                    base_tg = "https://api." + f"telegram.org/bot{TG_TOKEN}"
                    r_tg = requests.post(base_tg + "/sendPhoto", data={"chat_id": TG_CHAT, "photo": photos[0], "caption": msg[:1024]}, timeout=12) if photos else None
                    if not r_tg or r_tg.status_code != 200: requests.post(base_tg + "/sendMessage", data={"chat_id": TG_CHAT, "text": msg[:4096]}, timeout=12)
            time.sleep(1.5)
    with open("seen_ads.json", "w", encoding="utf-8") as f: json.dump(list(seen)[-15000:], f, ensure_ascii=False)

if __name__ == "__main__": main()

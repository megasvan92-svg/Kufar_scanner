import json, os, random, re, time
from urllib.parse import quote
import requests
from google import genai
from google.genai import types

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
TG_TOKEN = os.environ["TELEGRAM_TOKEN"]
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"]

HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
BASE = "https://api." + "kufar.by/search-api/v2/search/rendered-paginated?"
AD_DETAIL = "https://api." + "kufar.by/search-api/v2/item/"
IMG_BASE = "https://rms." + "kufar.by/v1/gallery/"

MAX_PRICE_BYN, MAX_CHECKS, SEEN_LIMIT, SEEN_FILE = 500.0, 20, 15000, "seen_ads.json"

FREE_BAD = (
    "щенок", "щенков", "щенк", "котенок", "котёнок", "котят", "кошка", "кошку", "кошки",
    "кота", "котов", "собака", "собаку", "собак", "в добрые руки", "в хорошие руки",
    "пристраивается", "ищет дом", "питомник", "хорек", "хорёк", "хорьк", "шиншилл",
    "кролик", "морская свинка", "морских свинок", "хомяк", "попугай", "черепах",
    "рыбок", "животн", "питом", "вещ", "одежд", "куртк", "пуховик", "пальто",
    "шуб", "дубленк", "джинс", "брюк", "штан", "кофт", "свитер", "джемпер", "рубашк",
    "футболк", "плать", "юбк", "костюм", "комбинезон", "шапк", "обув", "ботинк",
    "сапог", "кроссовк", "туфл", "кеды", "коляск", "автокресл", "автолюльк", "люльк",
    "кроватк", "манеж", "ходунк", "стульчик для кормления", "автозапчаст",
    "запчасти на авто", "запчасти для авто", "бампер", "крыло ", "фара ", "фары",
    "капот", "радиатор", "генератор", "стартер", "кпп", "акпп", "покрышк", "резина ",
    "шины", "диски литые", "штамповк", "стройматериал", "строительный материал",
    "плитк", "кафел", "керамогранит", "цемент", "штукатурк", "шпатлевк", "шпаклевк",
    "кирпич", "газосиликат", "гипсокартон", "линолеум", "ламинат", "паркет", "обои",
    "краск", "эмаль", "утеплител", "минват", "пеноплекс", "пенопласт", "доск", "брус",
    "фанер", "осб", "osb", "дверь ", "двери", "окно пвх", "стеклопакет", "раковин",
    "унитаз", "ванн", "смесител", "ремонт",
)
STOP_WORDS = (
    "чехол", "защитное стекло", "кабель", "зарядное", "наушники", "airpods", "батарейка",
    "коробка от", "инструкция от", "сломан на запчасти", "bluetooth", "jbl ", "яндекс станция",
    "силиконовый", "пластиковый контейнер", "сковорода", "кастрюля", "cd диск", "cd-диск",
    "dvd", "винил", "пластинк", "кассет", "прокат", "аренда", "lego", "лего", "елочн", "ёлочн",
    "макулатур", "хлам на вывоз",
) + FREE_BAD

ALLOW_WORDS = (
    "sharp", "panasonic", "national", "jvc", "олимп", "электроника", "корвет", "кливер",
    "прибой", "океан", "selena", "ленинград", "беларусь-5", "ростов", "союз-110",
    "конденсатор км", "снп", "рппм", "онп", "кт803", "кт904", "кт907", "п307", "п308", "п309",
    "пг2", "пг5", "пр2", "рэс-", "6с33с", "6н8с", "гм-70", "2а3", "300b", "планар", "nikkor",
    "noctilux", "sonnar", "angenieux", "мир-1а", "гелиос-40", "leica", "hasselblad",
    "зенит 1952", "фт-2", "фс-2", "киев-10", "киев-15", "стрела 3017", "штурманск",
    "амфибия", "нвч-30", "де люкс", "2209", "3055", "2809", "нб рб", "вкл", "неман",
    "мфз", "дфз", "лфз", "дулево", "конаково",
)

QUERIES = [
    "Planar 50 0.7", "Nikkor 6 2.8", "Noctilux 50", "Canon 1200 5.6", "Sonnar 1700",
    "Angenieux 50", "Мир-1А", "Гелиос-40", "Leica 0-Series", "Luxus II", "Doryu",
    "Hasselblad 500EL", "Nikon SP", "Зенит 1952", "Ленинград фотоаппарат", "ФТ-2",
    "Фотоснайпер ФС-2", "Киев-10", "Киев-15", "объектив ссср", "Стрела 3017", "Штурманские",
    "Амфибия НВЧ-30", "Полет Де Люкс", "часы Космос", "Ракета Амфибия", "Восток 2809",
    "Луч 2209", "Луч 3055", "Луч однострелочник", "Заря Минск часы", "Вымпел 2209",
    "часы ссср", "часы позолота", "часы серебро", "МФЗ статуэтка", "МФЗ фарфор",
    "Зубр фарфор", "Лявониха фарфор", "Нестерка фарфор", "Добруш фарфор", "Телеханы фарфор",
    "неман стекло", "неманская нить", "урановое стекло", "БХЗ хрусталь", "ЛФЗ статуэтка",
    "ЛФЗ фарфор", "агитфарфор", "Дулево статуэтка", "Конаково ЗиК", "Вербилки фарфор",
    "Полонное фарфор", "икона дерево", "складень медь", "Электроника-004", "Олимп-005",
    "Союз-110", "Ростов-105", "Беларусь-53", "Океан 209", "Selena приемник",
    "Ленинград-002", "Кливер 150АС", "Корвет 75АС", "Электроника 100АС", "Прибой усилитель",
    "конденсаторы КМ", "разъемы СНП", "РППМ", "КТ803", "КТ907", "П307", "ПГ2 переключатель",
    "РЭС-22", "6С33С", "ГМ-70", "знак отличник", "знак ударник", "ворошиловский стрелок",
    "осоавиахим", "депутат вс бсср", "мастер спорта ссср", "полтинник 1924", "рубль 1921",
    "монеты вкл", "серебро нб рб",
]

FREE_QUERIES = [
    "отдам даром минск", "отдам бесплатно минск", "заберите минск", "отдам минская область",
    "холодильник отдам", "стиральная машина отдам", "диван шкаф отдам", "инструмент отдам",
    "велосипед отдам", "монитор ноутбук отдам", "швейная машина отдам",
]

THREADS_QUERIES = [
    'site:threads.net ("отдам даром" OR "заберите" OR "вывезти") (Минск OR "Минской области")',
    'site:threads.net ("отдам бесплатно" OR "продам") (Минск OR "Минской области")',
]
PROMPT_ANTIK = """Ты опытный антиквар, нумизмат, фалерист и оценщик техники СССР/БССР в Беларуси.
Оцени лот по заголовку, описанию, цене, городу и фото. Бери ТОЛЬКО 7 направлений (без ёлочных игрушек и LEGO):
1. Редкие объективы и камеры (Planar 50/0.7, Nikkor 6/2.8, Noctilux 50/1.2, Canon EF 1200/5.6L, Sonnar 1700/4, Angenieux 50/1.5 S21, Мир-1А, Гелиос-40 белый/М39, Leica 0-Series/Luxus II, Doryu 2-16, Hasselblad 500EL Data, Nikon SP Black, Зенит 1952 ниточный, Ленинград пружинный, ФТ-2, ФС-2, Киев-10/15).
2. Часы СССР/БССР (Стрела 3017, Штурманские 1949–53, Амфибия НВЧ-30, Полет Де Люкс 29 камней/золото/гильоше, Космос, Ракета-Амфибия, Восток 2809; БССР: Луч 2209 ранний 2.9 мм/цветные/золото, Луч 3055, Луч однострелочник, Заря/Минск 50-х, Вымпел 2209; NOS, ромб с «М», «не котлета», гравировки, документы).
3. Белорусский фарфор и стекло (МФЗ 50–60-х, ДФЗ Добруш с клеймом зубра, Телеханы; «Неман» / «Niemen» 1883–1939, неманская нить, сульфидно-цинковое/урановое стекло; БХЗ двухслойный накладной хрусталь).
4. Фарфор СССР (ЛФЗ «Вне гр.» / «Made in USSR», агитфарфор, сказки, «Народы СССР», Уланова, пионеры, пограничники; Дулево, Конаково ЗиК, Вербилки, Киев, Полонное 50–60-х).
5. Аудиотехника и радиодетали СССР/БССР (Электроника-004, Олимп-005, Союз-110, Ростов-105, Беларусь-53/57/59, Океан 203–209/Selena, Ленинград-002/006, Кливер/Корвет 150АС/75АС, Электроника 100АС-060, Прибой; КМ, СНП/РППМ/ОНП до 1990 г., 133/134/565 с золотом, КТ803/904/907/П307–309, ПГ2/ПГ5/ПР2, РЭС-7/8/9/10/22, лампы 6С33С/6Н8С металл/ГМ-70/2А3/300B).
6. Значки и фалеристика СССР/БССР (тяжелый металл на винте с горячей эмалью 1920–50-х, отличники/ударники наркоматов, РККА, ворошиловский стрелок, ОСОАВИАХИМ/МОПР/Автодор/ДОСААФ, Депутат ВС БССР серебро, «Заслуженный... БССР», «Партизану Беларуси», КГБ/МВД/Прокуратура/Таможня, Мастер спорта СССР номерной серебро, космос/авиация 1957–65, ромбы ВУЗов 40–50-х).
7. Монеты, боны и иконы (серебро/золото РИ, полтинники/рубли СССР 1921–1927 и редкие до 1958, ВКЛ/Речь Посполитая, серебро/золото НБ РБ в капсулах, царские/ранние советские боны, дореволюционные иконы и медно-литая пластика — оценивай и визуально по фото).
Рынок РБ/СНГ в BYN должен быть >= 2x цены продавца (и рынок от 50 BYN), либо цена «Договорная» / 1–5 BYN.
Шаблон:
🏺 ЦЕННАЯ НАХОДКА!
Что это: [название, модель, год, металл/проба/состояние]
Цена продавца: [цена]
Реальный рынок РБ: [диапазон в BYN]
В чем ценность: [редкость/состояние/драгметаллы]
Иначе: МУСОР"""

PROMPT_FREE = """Оценщик вторичного рынка Минска и Минской области. Лот за 0 BYN.
Бери ТОЛЬКО рабочие/ликвидные бытовые вещи, электронику, мебель, инструмент или велосипеды от 25 BYN на вторичке РБ.
ЗАПРЕЩЕНО отбирать: животных/питомцев (кошек, собак, хомяков, котят, щенков и т.д.), одежду/вещи/обувь, детские коляски/автокресла/кроватки, автозапчасти/шины/диски, стройматериалы/ремонт, хлам/мусор/макулатуру.
Шаблон:
🎁 ЛИКВИД ДАРОМ!
Что это: [предмет и состояние]
Цена продавца: 0 BYN
Оценка вторички РБ: [диапазон в BYN]
Почему стоит забрать: [ликвидность]
Иначе: МУСОР"""

PROMPT_THREADS = """Найди через Google Search свежие посты в Threads (threads.net) по Минску и Минской области со словами «отдам даром», «заберите», «вывезти» или «продам».
НЕ включай животных/питомцев, одежду/вещи/обувь, детские коляски, автозапчасти/шины и стройматериалы.
Верни ТОЛЬКО JSON-массив:
[{"author":"...","city":"...","intent":"...","summary":"...","url":"..."}]
Если ничего нет — верни []."""

client = genai.Client(api_key=GEMINI_KEY, http_options={"api_version": "v1beta", "timeout": 25000})
def get_models():
    lite, flash = [], []
    bad = ("tts", "audio", "live", "image", "video", "embed", "thinking", "transcribe", "2.5")
    try:
        for m in client.models.list():
            n = m.name.replace("models/", "")
            if "generateContent" in (getattr(m, "supported_actions", []) or []) and not any(x in n.lower() for x in bad):
                (lite if "flash-lite" in n.lower() else flash if "flash" in n.lower() else []).append(n)
    except Exception as e:
        print("List err:", e, flush=True)
    res = sorted(lite, reverse=True) + sorted(flash, reverse=True) or ["gemini-flash-lite-latest", "gemini-flash-latest"]
    print("Models:", res[:4], flush=True)
    return res


def send_tg(text, photo=None):
    base = "https://api." + "telegram.org/bot" + TG_TOKEN
    try:
        r = requests.post(base + "/sendPhoto", data={"chat_id": TG_CHAT, "photo": photo, "caption": text[:1024]}, timeout=12) if photo else None
        if not r or r.status_code != 200:
            r = requests.post(base + "/sendMessage", data={"chat_id": TG_CHAT, "text": text[:4096]}, timeout=12)
        print("TG:", r.status_code, flush=True)
    except Exception as e:
        print("TG err:", e, flush=True)


def parse_price(ad):
    raw = ad.get("price_byn")
    if raw is None or raw == "":
        return None, "Договорная"
    try:
        kop = int(raw)
    except (ValueError, TypeError):
        return None, "Договорная"
    return (0.0, "0 BYN") if kop <= 0 else (kop / 100.0, f"{kop / 100.0:.2f} BYN")


def extract_city(ad):
    for p in ad.get("ad_parameters") or []:
        if p.get("p") in ("area", "region") and p.get("vl"):
            vl = p["vl"]
            return vl[0] if isinstance(vl, list) else str(vl)
    return "РБ"


def get_desc(ad_id):
    try:
        r = requests.get(f"{AD_DETAIL}{ad_id}/rendered?lang=ru", headers=HEADERS, timeout=8)
        if r.status_code == 200:
            return (r.json().get("result", {}).get("body", "") or "").strip()[:1200]
    except Exception:
        pass
    return ""


def ask_ai(contents, models, use_search=False):
    cfg = types.GenerateContentConfig(tools=[{"google_search": {}}]) if use_search else None
    while models:
        m = models[0]
        try:
            kw = {"model": m, "contents": contents}
            if cfg:
                kw["config"] = cfg
            txt = (getattr(client.models.generate_content(**kw), "text", None) or "").strip()
            if txt:
                return txt
            models.pop(0)
        except Exception as e:
            err = str(e)
            print(f"AI err ({m}): {err[:100]}", flush=True)
            if any(k in err for k in ("404", "NOT_FOUND", "429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                models.pop(0)
                if not models:
                    time.sleep(4)
                    return None
            else:
                time.sleep(1)
                return None
    return None


def build_urls():
    q_list, f_list = list(QUERIES), list(FREE_QUERIES)
    random.shuffle(q_list)
    random.shuffle(f_list)
    urls = [("antik", BASE + "cat=4010&lang=ru&size=20&sort=lst.d")]
    urls += [("antik", BASE + f"cat=4010&lang=ru&query={quote(q)}&size=15&sort=lst.d") for q in q_list[:79]]
    urls += [("free", BASE + f"lang=ru&query={quote(fq)}&size=15&sort=lst.d") for fq in f_list]
    return urls


def has_free_bad(txt):
    low = (txt or "").lower()
    return any(w in low for w in FREE_BAD)


def scan_kufar(seen, models, cold):
    checked = sent = 0
    for mode, u in build_urls():
        if checked >= MAX_CHECKS or not models:
            break
        try:
            ads = requests.get(u, headers=HEADERS, timeout=10).json().get("ads", []) or []
        except Exception:
            continue
        for ad in ads:
            if checked >= MAX_CHECKS or not models:
                break
            ad_id = str(ad.get("ad_id") or "")
            if not ad_id or ad_id in seen:
                continue
            if cold:
                seen.add(ad_id)
                continue

            title, city = ad.get("subject") or "Без названия", extract_city(ad)
            pval, pstr = parse_price(ad)
            tlow = title.lower()

            if mode == "free":
                if ("минск" not in city.lower() and "минская" not in city.lower()) or (pval is not None and pval > 0) or has_free_bad(tlow):
                    seen.add(ad_id)
                    continue
            elif pval is not None and pval > MAX_PRICE_BYN and not (1.0 <= pval <= 5.0):
                seen.add(ad_id)
                continue

            if any(w in tlow for w in STOP_WORDS) and not any(w in tlow for w in ALLOW_WORDS):
                seen.add(ad_id)
                continue

            desc = get_desc(ad_id)
            blow = f"{title} {desc}".lower()
            if (mode == "free" and has_free_bad(blow)) or (not any(w in blow for w in ALLOW_WORDS) and any(w in blow for w in STOP_WORDS)):
                seen.add(ad_id)
                continue

            max_imgs = 1 if mode == "free" else 3
            photos = [IMG_BASE + i["path"] for i in (ad.get("images") or [])[:max_imgs] if isinstance(i, dict) and i.get("path")]
            contents = [f"{PROMPT_FREE if mode == 'free' else PROMPT_ANTIK}\n\nЗаголовок: {title}\nЦена: {pstr}\nГород: {city}\nОписание: {desc or 'Нет'}"]
            for pu in photos:
                try:
                    ir = requests.get(pu, timeout=8)
                    if ir.status_code == 200 and ir.content:
                        contents.append(types.Part.from_bytes(data=ir.content, mime_type="image/jpeg"))
                except Exception:
                    pass

            ans = ask_ai(contents, models, use_search=False)
            if ans:
                seen.add(ad_id)
                checked += 1
                print(f"Ad {ad_id} [{mode}] ({title[:24]}) -> {ans[:32]}", flush=True)
                up = ans.upper()
                if "МУСОР" not in up and ("ЦЕННАЯ НАХОДКА" in up or "ЛИКВИД ДАРОМ" in up):
                    if mode == "free" and has_free_bad(f"{title} {desc} {ans}"):
                        continue
                    link = "https://www." + f"kufar.by/item/{ad_id}"
                    send_tg(f"{ans}\n📍 Город: {city}\n🔗 Ссылка: {link}", photo=photos[0] if photos else None)
                    sent += 1
                time.sleep(2)
    return checked, sent
    def scan_threads(seen, models, cold):
    if not models:
        return 0
    sent = 0
    for tq in THREADS_QUERIES:
        if not models:
            break
        raw = ask_ai(f"{PROMPT_THREADS}\n\nЗапрос: {tq}", models, use_search=True) or ""
        m = re.search(r"\[[\s\S]*\]", re.sub(r"```(?:json)?\s*|\s*```", "", raw).strip())
        if not m:
            continue
        try:
            items = json.loads(m.group(0))
        except Exception:
            continue
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict):
                continue
            url, summ = (it.get("url") or "").strip(), (it.get("summary") or "").strip()
            if (not url and not summ) or has_free_bad(f"{summ} {it.get('intent') or ''}"):
                continue
            key = "threads:" + (url or summ[:120])
            if key in seen:
                continue
            seen.add(key)
            if cold:
                continue
            send_tg(
                f"🧵 THREADS ({(it.get('intent') or 'пост').strip()})\n"
                f"👤 Автор: {(it.get('author') or 'Threads').strip()}\n"
                f"📍 Локация: {(it.get('city') or 'Минск / Минская обл.').strip()}\n"
                f"📝 Суть: {summ}\n"
                f"🔗 Ссылка: {url or 'не указана'}"
            )
            sent += 1
            time.sleep(1.5)
    return sent


def main():
    seen_list = [str(x) for x in json.load(open(SEEN_FILE, encoding="utf-8"))] if os.path.exists(SEEN_FILE) else []
    seen = set(seen_list)
    cold = len(seen) < 50
    models = get_models()
    checked, kufar_sent = scan_kufar(seen, models, cold)
    threads_sent = scan_threads(seen, models, cold)
    merged = list(dict.fromkeys(seen_list + list(seen)))[-SEEN_LIMIT:]
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
    print(f"Done. cold_start={cold}, checked={checked}, kufar_sent={kufar_sent}, threads_sent={threads_sent}, seen_total={len(merged)}", flush=True)


if __name__ == "__main__":
    main()
        return 0
    sent = 0
    for tq in THREADS_QUERIES:
        if not models:
            break
        raw = ask_ai(f"{PROMPT_THREADS}\n\nЗапрос: {tq}", models, use_search=True) or ""
        m = re.search(r"\[[\s\S]*\]", re.sub(r"```(?:json)?\s*|\s*```", "", raw).strip())
        if not m:
            continue
        try:
            items = json.loads(m.group(0))
        except Exception:
            continue
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict):
                continue
            url, summ = (it.get("url") or "").strip(), (it.get("summary") or "").strip()
            if (not url and not summ) or has_free_bad(f"{summ} {it.get('intent') or ''}"):
                continue
            key = "threads:" + (url or summ[:120])
            if key in seen:
                continue
            seen.add(key)
            if cold:
                continue
            send_tg(
                f"🧵 THREADS ({(it.get('intent') or 'пост').strip()})\n"
                f"👤 Автор: {(it.get('author') or 'Threads').strip()}\n"
                f"📍 Локация: {(it.get('city') or 'Минск / Минская обл.').strip()}\n"
                f"📝 Суть: {summ}\n"
                f"🔗 Ссылка: {url or 'не указана'}"
            )
            sent += 1
            time.sleep(1.5)
    return sent


def main():
    seen_list = [str(x) for x in json.load(open(SEEN_FILE, encoding="utf-8"))] if os.path.exists(SEEN_FILE) else []
    seen = set(seen_list)
    cold = len(seen) < 50
    models = get_models()
    checked, kufar_sent = scan_kufar(seen, models, cold)
    threads_sent = scan_threads(seen, models, cold)
    merged = list(dict.fromkeys(seen_list + list(seen)))[-SEEN_LIMIT:]
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
    print(f"Done. cold_start={cold}, checked={checked}, kufar_sent={kufar_sent}, threads_sent={threads_sent}, seen_total={len(merged)}", flush=True)


if __name__ == "__main__":
    main()

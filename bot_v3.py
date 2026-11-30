import json
import os
import random
import re
import time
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

MAX_PRICE_BYN = 500.0
MAX_CHECKS = 35
SEEN_LIMIT = 15000
SEEN_FILE = "seen_ads.json"

STOP_WORDS = (
    "чехол", "защитное стекло", "кабель", "зарядное", "наушники", "airpods",
    "ремешок для", "браслет для фитнес", "mi band", "apple watch", "батарейка",
    "коробка от", "пустая коробка", "инструкция от", "сломан на запчасти",
    "bluetooth", "блютуз", "jbl ", "яндекс станция", "алиса", "сабвуфер авто",
    "автомагнитола", "силиконовый", "пластиковый контейнер", "сковорода", "кастрюля",
    "cd диск", "cd-диск", "cd диски", "dvd", "компакт-диск", "подставка для cd",
    "диски сд", "лицензионный cd", "винил", "пластинк", "кассет", "прокат", "аренда",
    "lego", "лего", "елочн", "ёлочн", "макулатур", "хлам на вывоз",
)

ALLOW_WORDS = (
    "sharp", "panasonic", "national", "jvc", "олимп", "электроника", "корвет",
    "кливер", "прибой", "океан", "selena", "ленинград", "беларусь-5", "ростов",
    "союз-110", "конденсатор км", "снп", "рппм", "онп", "кт803", "кт904", "кт907",
    "п307", "п308", "п309", "пг2", "пг5", "пр2", "рэс-", "6с33с", "6н8с", "гм-70",
    "2а3", "300b", "планар", "nikkor", "noctilux", "sonnar", "angenieux", "мир-1а",
    "гелиос-40", "leica", "hasselblad", "зенит 1952", "фт-2", "фс-2", "киев-10",
    "киев-15", "стрела 3017", "штурманск", "амфибия", "нвч-30", "де люкс", "2209",
    "3055", "2809", "нб рб", "вкл", "неман", "мфз", "дфз", "лфз", "дулево", "конаково",
)

QUERIES = [
    "Planar 50 0.7", "Nikkor 6 2.8", "Noctilux 50", "Canon 1200 5.6", "Sonnar 1700",
    "Angenieux 50", "Мир-1А", "Гелиос-40", "Leica 0-Series", "Luxus II",
    "Doryu", "Hasselblad 500EL", "Nikon SP", "Зенит 1952", "Ленинград фотоаппарат",
    "ФТ-2", "Фотоснайпер ФС-2", "Киев-10", "Киев-15", "объектив ссср",
    "Стрела 3017", "Штурманские", "Амфибия НВЧ-30", "Полет Де Люкс", "часы Космос",
    "Ракета Амфибия", "Восток 2809", "Луч 2209", "Луч 3055", "Луч однострелочник",
    "Заря Минск часы", "Вымпел 2209", "часы ссср", "часы позолота", "часы серебро",
    "МФЗ статуэтка", "МФЗ фарфор", "Зубр фарфор", "Лявониха фарфор", "Нестерка фарфор",
    "Добруш фарфор", "Телеханы фарфор", "неман стекло", "неманская нить", "урановое стекло",
    "БХЗ хрусталь", "ЛФЗ статуэтка", "ЛФЗ фарфор", "агитфарфор", "Дулево статуэтка",
    "Конаково ЗиК", "Вербилки фарфор", "Полонное фарфор", "икона дерево", "складень медь",
    "Электроника-004", "Олимп-005", "Союз-110", "Ростов-105", "Беларусь-53",
    "Океан 209", "Selena приемник", "Ленинград-002", "Кливер 150АС", "Корвет 75АС",
    "Электроника 100АС", "Прибой усилитель", "конденсаторы КМ", "разъемы СНП", "РППМ",
    "КТ803", "КТ907", "П307", "ПГ2 переключатель", "РЭС-22", "6С33С", "ГМ-70",
    "знак отличник", "знак ударник", "ворошиловский стрелок", "осоавиахим", "депутат вс бсср",
    "мастер спорта ссср", "полтинник 1924", "рубль 1921", "монеты вкл", "серебро нб рб",
]

FREE_QUERIES = [
    "отдам даром минск", "отдам бесплатно минск", "заберите минск", "отдам минская область",
    "холодильник отдам", "стиральная машина отдам", "диван шкаф отдам", "инструмент отдам",
    "велосипед отдам", "монитор ноутбук отдам", "стройматериалы отдам", "швейная машина отдам",
]

THREADS_QUERIES = [
    'site:threads.net ("отдам даром" OR "заберите" OR "вывезти") (Минск OR "Минской области")',
    'site:threads.net ("отдам бесплатно" OR "продам") (Минск OR "Минская область")',
]

PROMPT_KUFAR_ANTIK = """Ты опытный антиквар, нумизмат, фалерист и оценщик техники СССР/БССР в Беларуси.
Оцени лот по заголовку, описанию, цене, городу и фото.
Отбирай ТОЛЬКО предметы из 7 направлений (ёлочные игрушки и LEGO НЕ отбирай):
1. Редкие объективы и камеры (Carl Zeiss Planar 50/0.7, Nikkor 6/2.8, Leica Noctilux 50/1.2, Canon EF 1200/5.6L, Zeiss Apo Sonnar 1700/4, Angenieux 50/1.5 S21, Мир-1А 37/2.8, Гелиос-40 белый/М39, Leica 0-Series, Luxus II, Doryu 2-16, Hasselblad 500EL Data, Nikon SP Black, Зенит 1952 ниточный, Ленинград пружинный, ФТ-2, ФС-2, Киев-10/15).
2. Часы СССР и БССР (Стрела 3017, Штурманские 1949–53, Амфибия НВЧ-30, Полет Де Люкс 29 камней/золото/гильоше, Космос, Ракета-Амфибия, Восток 2809; БССР: Луч 2209 ранний 2.9 мм/цветные/золото, Луч 3055, Луч однострелочник, Заря/Минск 50-х, Вымпел 2209; учитывай NOS, клеймо ромб с «М», «не котлета», гравировки, документы).
3. Белорусский фарфор и стекло (МФЗ 50–60-х, ДФЗ Добруш с клеймом зубра, Телеханы; стеклозавод «Неман» / «Niemen» 1883–1939, неманская нить, сульфидно-цинковое/урановое стекло; БХЗ двухслойный накладной хрусталь).
4. Фарфор СССР (ЛФЗ «Вне гр.» / «Made in USSR», агитфарфор, сказки, «Народы СССР», Уланова, пионеры, пограничники; Дулево, Конаково ЗиК, Вербилки, Киев, Полонное 50–60-х).
5. Аудиотехника и радиодетали СССР/БССР (бобинники 0-го класса Электроника-004, Олимп-005, Союз-110, Ростов-105; радиолы Беларусь-53/57/59; приемники Океан 203–209 / Selena, Ленинград-002/006; акустика Кливер/Корвет 150АС/75АС, Электроника 100АС-060; усилители Прибой; конденсаторы КМ, разъемы СНП/РППМ/ОНП до 1990 г., 133/134/565 с золотом, КТ803/904/907/П307–309, ПГ2/ПГ5/ПР2, РЭС-7/8/9/10/22, лампы 6С33С/6Н8С металл/ГМ-70/2А3/300B).
6. Значки и фалеристика СССР/БССР (тяжелый металл на винте с горячей эмалью 1920–50-х, отличники/ударники наркоматов, РККА, ворошиловский стрелок, ОСОАВИАХИМ/МОПР/Автодор/ДОСААФ, Депутат ВС БССР серебро, «Заслуженный... БССР», «Партизану Беларуси», КГБ/МВД/Прокуратура/Таможня, Мастер спорта СССР номерной серебро, космос/авиация 1957–65, ромбы ВУЗов 40–50-х).
7. Монеты, боны и иконы (серебро/золото РИ, полтинники/рубли СССР 1921–1927 и редкие погодовки до 1958, ВКЛ/Речь Посполитая, серебро/золото НБ РБ в капсулах, царские/ранние советские боны, дореволюционные иконы и медно-литая пластика — оценивай визуально по фото даже без подробного описания).

Правило цены: бери лот только если реальный рынок в РБ и СНГ (Авито/Мешок в пересчёте на BYN) минимум в 2 раза выше цены продавца (и рынок от 50 BYN), либо если цена «Договорная» / 1–5 BYN.
Если подходит — ответь строго по шаблону:
🏺 ЦЕННАЯ НАХОДКА!
Что это: [название, модель, год, металл/проба или состояние]
Цена продавца: [цена]
Реальный рынок РБ: [диапазон в BYN]
В чем ценность: [редкость, состояние или драгметаллы]
Если не подходит — ответь одним словом: МУСОР"""

PROMPT_KUFAR_FREE = """Ты оценщик вторичного рынка в Минске и Минской области.
Лот отдаётся бесплатно (0 BYN). Отбери только рабочие или ликвидные вещи (техника, мебель, инструмент, стройматериалы и др.), которые реально продаются на вторичке в РБ от 25 BYN и выше.
Жёстко отсеивай мусор, сломанный хлам, макулатуру, пустую тару и заведомо неликвид.
Если подходит — ответь строго по шаблону:
🎁 ЛИКВИД ДАРОМ!
Что это: [предмет и состояние по описанию/фото]
Цена продавца: 0 BYN
Оценка вторички РБ: [диапазон в BYN]
Почему стоит забрать: [ликвидность и польза]
Если не подходит — ответь одним словом: МУСОР"""

PROMPT_THREADS = """Найди через Google Search свежие публикации в Threads (threads.net) по Минску и Минской области со словами «отдам даром», «заберите», «вывезти» или «продам».
Верни ТОЛЬКО валидный JSON-список объектов (без markdown-оформления, если возможно, или чистый JSON-массив):
[
  {
    "author": "ник или имя",
    "city": "Минск или населённый пункт Минской области",
    "intent": "отдам даром / заберите / вывезти / продам",
    "summary": "кратко о чём пост",
    "url": "ссылка на пост из выдачи"
  }
]
Если подходящих постов не найдено, верни []."""

client = genai.Client(api_key=GEMINI_KEY, http_options={"api_version": "v1beta", "timeout": 25000})


def build_search_urls():
    urls = [("antik", BASE + "cat=4010&lang=ru&size=20&sort=lst.d")]
    shuffled_q = list(QUERIES)
    random.shuffle(shuffled_q)
    for q in shuffled_q[:79]:
        urls.append(("antik", BASE + f"cat=4010&lang=ru&query={quote(q)}&size=15&sort=lst.d"))
    shuffled_f = list(FREE_QUERIES)
    random.shuffle(shuffled_f)
    for fq in shuffled_f:
        urls.append(("free", BASE + f"lang=ru&query={quote(fq)}&size=15&sort=lst.d"))
    return urls


def get_models():
    lite, flash = [], []
    bad = ("tts", "audio", "live", "image", "video", "embed", "thinking", "transcribe")
    try:
        for m in client.models.list():
            n = m.name.replace("models/", "")
            actions = getattr(m, "supported_actions", []) or []
            if "generateContent" in actions and not any(x in n.lower() for x in bad):
                if "flash-lite" in n.lower():
                    lite.append(n)
                elif "flash" in n.lower():
                    flash.append(n)
    except Exception as e:
        print("List err:", e, flush=True)
    res = sorted(lite, reverse=True) + sorted(flash, reverse=True) or [
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
    ]
    print("Models:", res[:4], flush=True)
    return res


def send_tg(text, photo=None):
    base = "https://api." + "telegram.org/bot" + TG_TOKEN
    try:
        r = None
        if photo:
            r = requests.post(
                base + "/sendPhoto",
                data={"chat_id": TG_CHAT, "photo": photo, "caption": text[:1024]},
                timeout=12,
            )
        if not r or r.status_code != 200:
            r = requests.post(
                base + "/sendMessage",
                data={"chat_id": TG_CHAT, "text": text[:4096], "disable_web_page_preview": False},
                timeout=12,
            )
        print("TG:", r.status_code, flush=True)
    except Exception as e:
        print("TG err:", e, flush=True)


def parse_price_byn(ad):
    raw = ad.get("price_byn")
    if raw is None or raw == "":
        return None, "Договорная"
    try:
        kop = int(raw)
    except (ValueError, TypeError):
        return None, "Договорная"
    if kop <= 0:
        return 0.0, "0 BYN"
    byn = kop / 100.0
    return byn, f"{byn:.2f} BYN"


def extract_city(ad):
    for p in ad.get("ad_parameters") or []:
        if p.get("p") in ("area", "region") and p.get("vl"):
            vl = p["vl"]
            return vl[0] if isinstance(vl, list) else str(vl)
    return "РБ"


def is_minsk_region(city):
    c = (city or "").lower()
    return "минск" in c or "минская" in c


def passes_local_filter(title, desc, mode):
    text = f"{title} {desc}".lower()
    if any(w in text for w in ALLOW_WORDS):
        return True
    if any(w in text for w in STOP_WORDS):
        return False
    return mode in ("antik", "free")


def get_desc(ad_id):
    try:
        r = requests.get(f"{AD_DETAIL}{ad_id}/rendered?lang=ru", headers=HEADERS, timeout=8)
        if r.status_code == 200:
            return (r.json().get("result", {}).get("body", "") or "").strip()[:1200]
    except Exception:
        pass
    return ""


def ask_ai(contents, models, use_search=False):
    config = None
    if use_search:
        try:
            config = types.GenerateContentConfig(tools=[{"google_search": {}}])
        except Exception:
            config = None

    for m in list(models):
        try:
            kwargs = {"model": m, "contents": contents}
            if config is not None:
                kwargs["config"] = config
            resp = client.models.generate_content(**kwargs)
            txt = (getattr(resp, "text", None) or "").strip()
            if txt:
                return txt
        except Exception as e:
            err = str(e)
            print(f"AI err ({m}): {err[:110]}", flush=True)
            if any(k in err for k in ("404", "NOT_FOUND", "429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                if m in models and len(models) > 1:
                    models.remove(m)
            time.sleep(1)
    return None


def scan_kufar(seen, models, is_cold_start):
    checked = 0
    urls = build_search_urls()

    for mode, u in urls:
        if checked >= MAX_CHECKS or not models:
            break
        try:
            resp = requests.get(u, headers=HEADERS, timeout=10)
            if resp.status_code != 200:
                continue
            ads = resp.json().get("ads", []) or []
        except Exception:
            continue

        for ad in ads:
            if checked >= MAX_CHECKS or not models:
                break
            ad_id = str(ad.get("ad_id") or "")
            if not ad_id or ad_id in seen:
                continue

            if is_cold_start:
                seen.add(ad_id)
                continue

            title = ad.get("subject") or "Без названия"
            city = extract_city(ad)
            price_val, price_str = parse_price_byn(ad)

            if mode == "free":
                if not is_minsk_region(city):
                    seen.add(ad_id)
                    continue
                if price_val is not None and price_val > 0:
                    seen.add(ad_id)
                    continue
            else:
                # Разрешаем договорную, 1-5 BYN и цены до MAX_PRICE_BYN
                if price_val is not None and price_val > MAX_PRICE_BYN and not (1.0 <= price_val <= 5.0):
                    seen.add(ad_id)
                    continue

            if any(w in title.lower() for w in STOP_WORDS) and not any(w in title.lower() for w in ALLOW_WORDS):
                seen.add(ad_id)
                continue

            desc = get_desc(ad_id)
            if not passes_local_filter(title, desc, mode):
                seen.add(ad_id)
                continue

            link = "https://www." + f"kufar.by/item/{ad_id}"
            photos = [
                IMG_BASE + i["path"]
                for i in (ad.get("images") or [])[:3]
                if isinstance(i, dict) and i.get("path")
            ]
            first_photo_url = photos[0] if photos else None

            prompt = PROMPT_KUFAR_FREE if mode == "free" else PROMPT_KUFAR_ANTIK
            contents = [
                f"{prompt}\n\nЗаголовок: {title}\nЦена: {price_str}\nГород: {city}\nОписание: {desc or 'Нет'}"
            ]
            for pu in photos:
                try:
                    img_resp = requests.get(pu, timeout=8)
                    if img_resp.status_code == 200 and img_resp.content:
                        contents.append(types.Part.from_bytes(data=img_resp.content, mime_type="image/jpeg"))
                except Exception:
                    pass

            ans = ask_ai(contents, models, use_search=False)
            if ans:
                seen.add(ad_id)
                checked += 1
                print(f"Ad {ad_id} [{mode}] ({title[:24]}) -> {ans[:32]}", flush=True)
                upper = ans.upper()
                if "МУСОР" not in upper and ("ЦЕННАЯ НАХОДКА" in upper or "ЛИКВИД ДАРОМ" in upper):
                    msg = f"{ans}\n📍 Город: {city}\n🔗 Ссылка: {link}"
                    send_tg(msg, photo=first_photo_url)
                time.sleep(1.5)

    return checked


def extract_json_array(raw_text):
    if not raw_text:
        return []
    cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", raw_text).strip()
    match = re.search(r"\[[\s\S]*\]", cleaned)
    if not match:
        return []
    try:
        data = json.loads(match.group(0))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def scan_threads(seen, models, is_cold_start):
    if not models:
        return 0
    sent = 0
    for tq in THREADS_QUERIES:
        raw = ask_ai(f"{PROMPT_THREADS}\n\nЗапрос: {tq}", models, use_search=True)
        items = extract_json_array(raw)
        for item in items:
            if not isinstance(item, dict):
                continue
            url = (item.get("url") or "").strip()
            summary = (item.get("summary") or "").strip()
            if not url and not summary:
                continue
            key = "threads:" + (url or summary[:120])
            if key in seen:
                continue
            seen.add(key)
            if is_cold_start:
                continue
            author = (item.get("author") or "Threads").strip()
            city = (item.get("city") or "Минск / Минская обл.").strip()
            intent = (item.get("intent") or "пост").strip()
            msg = (
                f"🧵 THREADS ({intent})\n"
                f"👤 Автор: {author}\n"
                f"📍 Локация: {city}\n"
                f"📝 Суть: {summary}\n"
                f"🔗 Ссылка: {url or 'не указана'}"
            )
            send_tg(msg, photo=None)
            sent += 1
            time.sleep(1)
    return sent


def load_seen():
    if not os.path.exists(SEEN_FILE):
        return []
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return [str(x) for x in data] if isinstance(data, list) else []
    except Exception:
        return []


def save_seen(seen_list):
    trimmed = seen_list[-SEEN_LIMIT:]
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)


def main():
    seen_list = load_seen()
    seen = set(seen_list)
    is_cold_start = len(seen) < 50
    models = get_models()

    checked = scan_kufar(seen, models, is_cold_start)
    threads_sent = scan_threads(seen, models, is_cold_start)

    merged = list(dict.fromkeys(seen_list + list(seen)))
    save_seen(merged)
    print(f"Done. cold_start={is_cold_start}, checked={checked}, threads_sent={threads_sent}, seen_total={len(merged[-SEEN_LIMIT:])}", flush=True)


if __name__ == "__main__":
    main()

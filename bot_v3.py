import os
import re
import json
import time
import requests
from google import genai
from google.genai import types

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
TG_TOKEN = os.environ["TELEGRAM_TOKEN"]
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"]

HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
BASE = "https://api." + "kufar.by/search-api/v2/search/rendered-paginated?"
AD_DETAIL_BASE = "https://api." + "kufar.by/search-api/v2/item/"
IMG_BASE = "https://rms." + "kufar.by/v1/gallery/"

# Точные разделы с ваших скриншотов
CATEGORY_SLUGS = [
    "antikvariat-i-kollekcii",       # Антиквариат и Коллекционирование
    "audiotehnika",                  # Аудиотехника
    "fototehnika-i-optika",          # Фототехника и оптика
    "predmety-interera-zerkala",     # Предметы интерьера, зеркала
    "posuda-i-kuhonnye-aksessuary",  # Посуда и кухонные аксессуары
]

STOP_WORDS = (
    "чехол", "защитное стекло", "кабель", "зарядное", "наушники", "airpods",
    "ремешок для", "браслет для фитнес", "mi band", "apple watch", "батарейка",
    "коробка от", "пустая коробка", "инструкция от", "сломан на запчасти",
    "bluetooth", "блютуз", "jbl ", "яндекс станция", "алиса", "сабвуфер авто",
    "автомагнитола", "силиконовый", "пластиковый контейнер", "сковорода", "кастрюля"
)

PROMPT = """Ты опытный антиквар, нумизмат и оценщик техники СССР в Минске.
Проанализируй заголовок, описание, город и все приложенные фото объявления.
Найди предметы с реальной коллекционной ценностью или содержанием драгметаллов (серебро, золото, позолота Au/Au10/Au20, палладий, платина, радиодетали СССР с КМ/золотом, редкая фото- и аудиотехника, фарфор, иконы, монеты) по цене ниже рынка РБ (от 50 BYN и выше) или по цене Договорная.
Жестко отсеивай современный масс-маркет, современную бытовую технику, обычную посуду из Икеи/магазинов, новоделы и китайские копии.

Если лот действительно ценный, ответь строго по шаблону:
🏺 ЦЕННАЯ НАХОДКА!
Что это: [точное название, модель, год, металл/проба или детали]
Цена продавца: [цена]
Реальный рынок РБ: [реальный диапазон цен в BYN]
В чем ценность: [редкость, тираж или содержание драгметаллов]

Если лот не представляет ценности — ответь одним словом: МУСОР"""

client = genai.Client(
    api_key=GEMINI_KEY,
    http_options={"api_version": "v1beta", "timeout": 25000}
)


def detect_category_ids():
    """Автоматически определяет актуальные ID категорий Куфара по их URL."""
    found = {}
    for slug in CATEGORY_SLUGS:
        try:
            r = requests.get(f"https://www.kufar.by/l/{slug}", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            m = re.search(r'"cat"\s*:\s*\["?(\d+)"?\]', r.text) or re.search(r'"category"\s*:\s*"?(\d+)"?', r.text)
            if m:
                found[slug] = m.group(1)
        except Exception as e:
            print(f"Cat err ({slug}):", e, flush=True)
    print("Detected categories:", found, flush=True)
    return found


def build_urls():
    cats = detect_category_ids()
    urls = []
    for slug, cat_id in cats.items():
        urls.append(BASE + f"cat={cat_id}&lang=ru&size=15&sort=lst.d")

    # Дополнительные сквозные запросы по всему Куфару (на случай если продавец ошибся разделом)
    urls.extend([
        BASE + "lang=ru&query=%D0%A1%D0%A1%D0%A1%D0%A0&size=15&sort=lst.d",                           # СССР
        BASE + "lang=ru&query=%D1%87%D0%B0%D1%81%D1%8B%20%D1%81%D1%81%D1%81%D1%80&size=15&sort=lst.d", # часы ссср
        BASE + "lang=ru&query=%D0%BF%D0%BE%D0%B7%D0%BE%D0%BB%D0%BE%D1%82&size=15&sort=lst.d",         # позолота
        BASE + "lang=ru&query=%D1%81%D0%B5%D1%80%D0%B5%D0%B1%D1%80%D0%BE&size=15&sort=lst.d",         # серебро
        BASE + "lang=ru&query=%D1%80%D0%B0%D0%B4%D0%B8%D0%BE%D0%B4%D0%B5%D1%82%D0%B0%D0%BB%D0%B8&size=15&sort=lst.d", # радиодетали
    ])
    return urls


def get_working_models():
    lite_models = []
    flash_models = []
    exclude = ("tts", "audio", "live", "image", "video", "embed", "thinking", "transcribe")

    try:
        for m in client.models.list():
            name = m.name.replace("models/", "")
            actions = getattr(m, "supported_actions", []) or []
            if "generateContent" not in actions:
                continue
            if any(x in name.lower() for x in exclude):
                continue
            if "flash-lite" in name.lower():
                lite_models.append(name)
            elif "flash" in name.lower():
                flash_models.append(name)
    except Exception as e:
        print("List models err:", e, flush=True)

    candidates = sorted(lite_models, reverse=True) + sorted(flash_models, reverse=True)
    if not candidates:
        candidates = ["gemini-2.5-flash-lite", "gemini-2.5-flash"]

    print("Available models:", candidates, flush=True)
    return candidates


def send_tg(text, photo=None):
    base = "https://api." + "telegram.org/bot" + TG_TOKEN
    try:
        if photo:
            r = requests.post(
                base + "/sendPhoto",
                data={"chat_id": TG_CHAT, "photo": photo, "caption": text[:1024]},
                timeout=12
            )
            if r.status_code != 200:
                r = requests.post(
                    base + "/sendMessage",
                    data={"chat_id": TG_CHAT, "text": text[:4096]},
                    timeout=12
                )
        else:
            r = requests.post(
                base + "/sendMessage",
                data={"chat_id": TG_CHAT, "text": text[:4096]},
                timeout=12
            )
        print("TG:", r.status_code, flush=True)
    except Exception as e:
        print("TG err:", e, flush=True)


def get_price(ad):
    price_byn = ad.get("price_byn", "0")
    if not price_byn or price_byn == "0":
        return "Договорная"
    try:
        return f"{int(price_byn) / 100:.2f} BYN"
    except ValueError:
        return "Договорная"


def get_city(ad):
    for param in ad.get("ad_parameters", []):
        if param.get("p") in ("area", "region"):
            val = param.get("vl")
            if isinstance(val, list) and val:
                return val
            if isinstance(val, str):
                return val
    return "РБ"


def fetch_ad_description(ad_id):
    try:
        url = f"{AD_DETAIL_BASE}{ad_id}/rendered?lang=ru"
        r = requests.get(url, headers=HEADERS, timeout=8)
        if r.status_code == 200:
            data = r.json()
            result = data.get("result", {})
            body = result.get("body", "") or ""
            return body.strip()[:1200]
    except Exception as e:
        print(f"Desc err ({ad_id}):", e, flush=True)
    return ""


def ask_gemini(contents, models):
    for m in list(models):
        try:
            res = client.models.generate_content(model=m, contents=contents)
            return (res.text or "").strip()
        except Exception as e:
            err = str(e)
            print(f"Gemini err ({m}): {err[:120]}", flush=True)
            if "404" in err or "NOT_FOUND" in err or "429" in err or "RESOURCE_EXHAUSTED" in err:
                models.remove(m)
            time.sleep(1)
    return None


def main():
    urls = build_urls()
    models = get_working_models()
    seen = set(json.load(open("seen_ads.json"))) if os.path.exists("seen_ads.json") else set()
    first = len(seen) < 50
    checked = 0

    for u in urls:
        if checked >= 12 or not models:
            break
        try:
            resp = requests.get(u, headers=HEADERS, timeout=10).json()
            ads = resp.get("ads", [])
            print(f"Kufar ads: {len(ads)}", flush=True)
        except Exception as e:
            print("Kufar err:", e, flush=True)
            continue

        for ad in ads:
            ad_id = str(ad.get("ad_id"))
            if not ad_id or ad_id in seen:
                continue

            if first:
                seen.add(ad_id)
                continue

            if checked >= 12 or not models:
                break

            title = ad.get("subject", "Без названия")
            if any(w in title.lower() for w in STOP_WORDS):
                seen.add(ad_id)
                continue

            price = get_price(ad)
            city = get_city(ad)
            link = ad.get("ad_link", f"https://kufar.by{ad_id}")
            description = fetch_ad_description(ad_id)

            images = ad.get("images") or []
            photo_urls = []
            for img in images[:3]:
                if isinstance(img, dict) and "path" in img:
                    photo_urls.append(IMG_BASE + img["path"])

            ad_text = (
                f"{PROMPT}\n\n"
                f"Заголовок: {title}\n"
                f"Цена: {price}\n"
                f"Город: {city}\n"
                f"Описание продавца: {description if description else 'Нет описания'}"
            )
            contents = [ad_text]

            for p_url in photo_urls:
                try:
                    img_data = requests.get(p_url, timeout=8).content
                    contents.append(
                        types.Part.from_bytes(data=img_data, mime_type="image/jpeg")
                    )
                except Exception as e:
                    print("Img err:", e, flush=True)

            answer = ask_gemini(contents, models)

            if answer:
                seen.add(ad_id)
                checked += 1
                print(f"Ad {ad_id} ({title[:25]}) -> {answer[:35]}", flush=True)

                if "МУСОР" not in answer.upper() and "ЦЕННАЯ НАХОДКА" in answer.upper():
                    msg = f"{answer}\n📍 Город: {city}\n🔗 Ссылка: {link}"
                    first_photo = photo_urls if photo_urls else None
                    send_tg(msg, photo=first_photo)

            time.sleep(2)

    with open("seen_ads.json", "w", encoding="utf-8") as f:
        json.dump(list(seen)[-3000:], f, ensure_ascii=False)


if __name__ == "__main__":
    main()

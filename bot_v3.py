import os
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
IMG_BASE = "https://rms." + "kufar.by/v1/list_thumbs_2x/"

URLS = [
    BASE + "cat=12010&lang=ru&size=15&sort=lst.d",
    BASE + "cat=5040&lang=ru&size=15&sort=lst.d",
    BASE + "cat=5060&lang=ru&size=15&sort=lst.d",
    BASE + "cat=11060&lang=ru&size=15&sort=lst.d",
    BASE + "lang=ru&query=%D0%A1%D0%A1%D0%A1%D0%A0&size=15&sort=lst.d"
]

PROMPT = """Ты опытный антиквар и оценщик техники СССР в Минске. Найди предметы с коллекционной ценностью или содержанием драгметаллов (серебро, золото, позолота, палладий, платина) дешевле рынка РБ (от 50 BYN и выше) или по цене Договорная. Отсеивай ширпотреб и копии.
Если лот ценный, ответь по шаблону:
🏺 ЦЕННАЯ НАХОДКА!
Что это: [название, модель, металл/проба]
Цена продавца: [цена]
Реальный рынок РБ: [диапазон]
В чем ценность: [редкость или драгметаллы]
Если не подходит — ответь одним словом: МУСОР"""

# Используем v1beta, так как все бесплатные Flash и Flash-Lite модели доступны там
client = genai.Client(
    api_key=GEMINI_KEY,
    http_options={"api_version": "v1beta", "timeout": 20000}
)


def get_working_models():
    """Автоматически получает список доступных текстово-визуальных моделей для ключа."""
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

    # Сначала ставим Lite-модели (у них самый большой бесплатный лимит), затем обычные Flash
    candidates = sorted(lite_models, reverse=True) + sorted(flash_models, reverse=True)
    if not candidates:
        candidates = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.6-flash"]

    print("Available models:", candidates, flush=True)
    return candidates


def send_tg(text, photo=None):
    base = "https://api." + "telegram.org/bot" + TG_TOKEN
    try:
        if photo:
            r = requests.post(
                base + "/sendPhoto",
                data={"chat_id": TG_CHAT, "photo": photo, "caption": text[:1024]},
                timeout=10
            )
        else:
            r = requests.post(
                base + "/sendMessage",
                data={"chat_id": TG_CHAT, "text": text},
                timeout=10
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


def ask_gemini(contents, models):
    for m in list(models):
        try:
            res = client.models.generate_content(model=m, contents=contents)
            return (res.text or "").strip()
        except Exception as e:
            err = str(e)
            print(f"Gemini err ({m}): {err[:120]}", flush=True)
            # Если модели нет или исчерпан суточный лимит (429), убираем её из списка на этот запуск
            if "404" in err or "NOT_FOUND" in err or "429" in err or "RESOURCE_EXHAUSTED" in err:
                models.remove(m)
            time.sleep(1)
    return None


def main():
    models = get_working_models()
    seen = set(json.load(open("seen_ads.json"))) if os.path.exists("seen_ads.json") else set()
    first = len(seen) < 50
    checked = 0

    for u in URLS:
        if checked >= 10 or not models:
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

            seen.add(ad_id)

            if first:
                continue

            if checked >= 10 or not models:
                break

            title = ad.get("subject", "Без названия")
            price = get_price(ad)
            link = ad.get("ad_link", "")
            images = ad.get("images") or []
            photo_url = IMG_BASE + images[0]["path"] if images and isinstance(images[0], dict) and "path" in images[0] else None

            contents = [f"{PROMPT}\n\nЗаголовок: {title}\nЦена: {price}"]

            if photo_url:
                try:
                    img_data = requests.get(photo_url, timeout=8).content
                    contents.append(
                        types.Part.from_bytes(data=img_data, mime_type="image/jpeg")
                    )
                except Exception as e:
                    print("Img err:", e, flush=True)

            answer = ask_gemini(contents, models)
            checked += 1

            if answer:
                print(f"Ad {ad_id} -> {answer[:40]}", flush=True)
                if "МУСОР" not in answer.upper() and "ЦЕННАЯ НАХОДКА" in answer.upper():
                    msg = f"{answer}\n\n🔗 Ссылка: {link}"
                    send_tg(msg, photo=photo_url)

            time.sleep(2)

    with open("seen_ads.json", "w", encoding="utf-8") as f:
        json.dump(list(seen)[-2000:], f)


if __name__ == "__main__":
    main()

import os, json, time, requests
from google import genai
from google.genai import types

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
TG_TOKEN = os.environ["TELEGRAM_TOKEN"]
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"]

HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
BASE = "https://api." + "kufar.by/search-api/v2/search/rendered-paginated?"
URLS = [
    BASE + "cat=12010&lang=ru&size=30&sort=lst.d",
    BASE + "cat=5040&lang=ru&size=30&sort=lst.d",
    BASE + "cat=5060&lang=ru&size=30&sort=lst.d",
    BASE + "cat=11060&lang=ru&size=30&sort=lst.d",
    BASE + "lang=ru&query=%D0%A1%D0%A1%D0%A1%D0%A0&size=30&sort=lst.d"
]

PROMPT = """Ты опытный антиквар и оценщик техники СССР в Минске. Найди предметы с коллекционной ценностью или содержанием драгметаллов (серебро, золото, позолота, палладий, платина) дешевле рынка РБ (от 50 BYN и выше) или по цене Договорная. Отсеивай ширпотреб и копии.
Если лот ценный, ответь по шаблону:
🏺 ЦЕННАЯ НАХОДКА!
Что это: [название, модель, металл/проба]
Цена продавца: [цена]
Реальный рынок РБ: [диапазон]
В чем ценность: [редкость или драгметаллы]
Если не подходит — ответь одним словом: МУСОР"""

client = genai.Client(api_key=GEMINI_KEY)

def send_tg(text, photo=None):
    base = "https://api.telegram.org/bot" + TG_TOKEN
    if photo:
        r = requests.post(base + "/sendPhoto", data={"chat_id": TG_CHAT, "photo": photo, "caption": text[:1024]}, timeout=15)
    else:
        r = requests.post(base + "/sendMessage", data={"chat_id": TG_CHAT, "text": text}, timeout=15)
    print("TG:", r.status_code, r.text[:80])

def main():
    seen = set(json.load(open("seen_ads.json"))) if os.path.exists("seen_ads.json") else set()
    first = len(seen) == 0

    for u in URLS:
        try:
            ads = requests.get(u, headers=HEADERS, timeout=15).json().get("ads", [])
            print("Kufar ads:", len(ads))
        except Exception as e:
            print("Kufar err:", e)
            continue

        for ad in reversed(ads):
            aid = ad["ad_id"]
            if aid in seen: continue
            seen.add(aid)
            if first or not ad.get("images"): continue

            title = ad.get("subject", "")
            raw_p = ad.get("price_byn", 0)
            price = f"{int(raw_p) / 100} BYN" if raw_p and int(raw_p) > 0 else "Договорная"
            body = next((p.get("v", "") for p in ad.get("ad_parameters", []) if p.get("p") == "body"), "")

            parts = [f"Заголовок: {title}\nЦена: {price}\nОписание: {body}\n\n{PROMPT}"]
            first_img = None
            for img in ad["images"][:3]:
                if img.get("path"):
                    i_url = "https://rms." + "kufar.by/v1/gallery/" + img["path"]
                    if not first_img: first_img = i_url
                    try:
                        b = requests.get(i_url, headers=HEADERS, timeout=15).content
                        parts.append(types.Part.from_bytes(data=b, mime_type="image/jpeg"))
                    except: pass

            try:
                ans = client.models.generate_content(model="gemini-3.8-flash", contents=parts).text.strip()

                print(aid, title[:25], "->", ans[:30])
                if "ЦЕННАЯ НАХОДКА" in ans.upper():
                    item_link = "https://www." + f"kufar.by/item/{aid}"
                    send_tg(f"{ans}\n\n🔗 {item_link}", first_img)
                time.sleep(4.5)
            except Exception as e:
                print("Gemini err:", e)
                time.sleep(5)

    json.dump(list(seen)[-2000:], open("seen_ads.json", "w"))
    if first:
        send_tg("✅ Поиск антиквариата и техники СССР запущен!")

if __name__ == "__main__":
    main()

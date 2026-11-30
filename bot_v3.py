import os, re, json, time, requests
from google import genai
from google.genai import types

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
TG_TOKEN = os.environ["TELEGRAM_TOKEN"]
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"]

HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
BASE = "https://api." + "kufar.by/search-api/v2/search/rendered-paginated?"
AD_DETAIL = "https://api." + "kufar.by/search-api/v2/item/"
IMG_BASE = "https://rms." + "kufar.by/v1/gallery/"

SLUGS = ["antikvariat-i-kollekcii", "audiotehnika", "predmety-interera-zerkala"]

STOP_WORDS = (
    "чехол", "защитное стекло", "кабель", "зарядное", "наушники", "airpods",
    "ремешок для", "браслет для фитнес", "mi band", "apple watch", "батарейка",
    "коробка от", "пустая коробка", "инструкция от", "сломан на запчасти",
    "bluetooth", "блютуз", "jbl ", "яндекс станция", "алиса", "сабвуфер авто",
    "автомагнитола", "силиконовый", "пластиковый контейнер", "сковорода", "кастрюля",
    "cd диск", "cd-диск", "cd диски", "dvd", "компакт-диск", "подставка для cd",
    "диски сд", "лицензионный cd"
)

PROMPT = """Ты опытный антиквар, нумизмат и оценщик техники СССР в Минске.
Проанализируй заголовок, описание, город и приложенные фото объявления.
Найди предметы с реальной коллекционной ценностью или содержанием драгметаллов по цене ниже рынка РБ (от 50 BYN и выше) или по цене Договорная:
- драгметаллы (серебро, золото, позолота Au/Au10/Au20, палладий, платина, радиодетали СССР с КМ/золотом);
- редкие советские часы, фотоаппараты, объективы, винтажная аудиотехника;
- антикварный фарфор, статуэтки, иконы, монеты, редкие знаки;
- редкие советские ёлочные игрушки 1930-1960-х годов (на прищепках, ватные, сказочные серии, картонаж, редкие формовые фигурки).
Отсеивай современный масс-маркет, обычные CD/DVD-диски, современную технику, обычную посуду, массовые шары 80-х и копии.
Если лот ценный, ответь строго по шаблону:
🏺 ЦЕННАЯ НАХОДКА!
Что это: [название, модель, год, металл/проба]
Цена продавца: [цена]
Реальный рынок РБ: [диапазон в BYN]
В чем ценность: [редкость или драгметаллы]
Если не подходит — ответь одним словом: МУСОР"""

client = genai.Client(api_key=GEMINI_KEY, http_options={"api_version": "v1beta", "timeout": 25000})

def build_urls():
    urls, seen_ids = [], set()
    for s in SLUGS:
        try:
            r = requests.get(f"https://kufar.by{s}", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            m = re.search(r'"cat"\s*:\s*\["?(\d+)"?\]', r.text) or re.search(r'"category"\s*:\s*"?(\d+)"?', r.text)
            if m and m.group(1) not in seen_ids:
                seen_ids.add(m.group(1))
                urls.append(BASE + f"cat={m.group(1)}&lang=ru&size=15&sort=lst.d")
        except Exception as e:
            print("Cat err:", e, flush=True)
    print("Categories:", list(seen_ids), flush=True)
    urls += [
        BASE + "lang=ru&query=%D0%A1%D0%A1%D0%A1%D0%A0&size=15&sort=lst.d",
        BASE + "lang=ru&query=%D1%87%D0%B0%D1%81%D1%8B%20%D1%81%D1%81%D1%81%D1%80&size=15&sort=lst.d",
        BASE + "lang=ru&query=%D0%BF%D0%BE%D0%B7%D0%BE%D0%BB%D0%BE%D1%82&size=15&sort=lst.d",
        BASE + "lang=ru&query=%D1%81%D0%B5%D1%80%D0%B5%D0%B1%D1%80%D0%BE&size=15&sort=lst.d",
        BASE + "lang=ru&query=%D1%80%D0%B0%D0%B4%D0%B8%D0%BE%D0%B4%D0%B5%D1%82%D0%B0%D0%BB%D0%B8&size=15&sort=lst.d",
        BASE + "lang=ru&query=%D0%B5%D0%BB%D0%BE%D1%87%D0%BD%D1%8B%D0%B5%20%D0%B8%D0%B3%D1%80%D1%83%D1%88%D0%BA%D0%B8%20%D1%81%D1%81%D1%81%D1%80&size=15&sort=lst.d",
        BASE + "lang=ru&query=%D1%91%D0%BB%D0%BE%D1%87%D0%BD%D1%8B%D0%B5%20%D0%B8%D0%B3%D1%80%D1%83%D1%88%D0%BA%D0%B8%20%D1%81%D1%81%D1%81%D1%80&size=15&sort=lst.d",
    ]
    return urls

def get_models():
    lite, flash = [], []
    bad = ("tts", "audio", "live", "image", "video", "embed", "thinking", "transcribe")
    try:
        for m in client.models.list():
            n = m.name.replace("models/", "")
            if "generateContent" in (getattr(m, "supported_actions", []) or []) and not any(x in n.lower() for x in bad):
                (lite if "flash-lite" in n.lower() else flash).append(n) if "flash" in n.lower() else None
    except Exception as e:
        print("List err:", e, flush=True)
    res = sorted(lite, reverse=True) + sorted(flash, reverse=True) or ["gemini-2.5-flash-lite", "gemini-2.5-flash"]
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

def get_desc(ad_id):
    try:
        r = requests.get(f"{AD_DETAIL}{ad_id}/rendered?lang=ru", headers=HEADERS, timeout=8)
        if r.status_code == 200:
            return (r.json().get("result", {}).get("body", "") or "").strip()[:1200]
    except Exception:
        pass
    return ""

def ask_ai(contents, models):
    for m in list(models):
        try:
            return (client.models.generate_content(model=m, contents=contents).text or "").strip()
        except Exception as e:
            err = str(e)
            print(f"AI err ({m}): {err[:90]}", flush=True)
            if any(k in err for k in ("404", "NOT_FOUND", "429", "RESOURCE_EXHAUSTED")):
                models.remove(m)
            time.sleep(1)
    return None

def main():
    urls, models = build_urls(), get_models()
    seen = set(json.load(open("seen_ads.json"))) if os.path.exists("seen_ads.json") else set()
    first, checked = len(seen) < 50, 0

    for u in urls:
        if checked >= 12 or not models:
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
            if checked >= 12 or not models:
                break
            title = ad.get("subject", "Без названия")
            if any(w in title.lower() for w in STOP_WORDS):
                seen.add(ad_id)
                continue
            p_byn = ad.get("price_byn", "0")
            price = f"{int(p_byn)/100:.2f} BYN" if p_byn and p_byn != "0" and p_byn.isdigit() else "Договорная"
            city = next((p["vl"] if isinstance(p.get("vl"), list) and p["vl"] else p.get("vl") for p in ad.get("ad_parameters", []) if p.get("p") in ("area", "region") and p.get("vl")), "РБ")
            link = ad.get("ad_link", f"https://kufar.by{ad_id}")
            desc = get_desc(ad_id)
            photos = [IMG_BASE + i["path"] for i in (ad.get("images") or [])[:3] if isinstance(i, dict) and "path" in i]
            contents = [f"{PROMPT}\n\nЗаголовок: {title}\nЦена: {price}\nГород: {city}\nОписание: {desc or 'Нет'}"]
            for pu in photos:
                try:
                    contents.append(types.Part.from_bytes(data=requests.get(pu, timeout=8).content, mime_type="image/jpeg"))
                except Exception:
                    pass
            ans = ask_ai(contents, models)
            if ans:
                seen.add(ad_id)
                checked += 1
                print(f"Ad {ad_id} ({title[:22]}) -> {ans[:30]}", flush=True)
                if "МУСОР" not in ans.upper() and "ЦЕННАЯ НАХОДКА" in ans.upper():
                    send_tg(f"{ans}\n📍 Город: {city}\n🔗 Ссылка: {link}", photo=photos if photos else None)
            time.sleep(2)

    with open("seen_ads.json", "w", encoding="utf-8") as f:
        json.dump(list(seen)[-3000:], f, ensure_ascii=False)

if __name__ == "__main__":
    main()

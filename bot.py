import os
import json
import time
import requests
from google import genai
from google.genai import types

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json"
}

# Рабочие ссылки на внутреннее API поиска Куфара (сортировка: сначала новые)
# Чтобы искать только по Минску, добавьте "&rgn=7" в конец каждой ссылки
URLS_TO_CHECK = [
    "https://kufar.by",
    "https://kufar.by",
    "https://kufar.by",
    "https://kufar.by",
    "https://kufar.by"
]

PROMPT = """
Ты опытный антиквар, нумизмат и оценщик винтажной техники СССР/дореволюционного периода в Беларуси (Минск).
Твоя задача — найти на Куфаре предметы с реальной коллекционной ценностью или содержанием драгоценных металлов (серебро, золото, позолота, палладий, платина), которые продаются заметно дешевле рынка РБ (или по цене «Договорная»).

ЧТО ИЩЕМ И ЦЕНИМ:
1. Монеты, банкноты, награды/знаки: царское и раннее советское серебро/золото, редкие погодовки, монеты ВКЛ/Речи Посполитой, серебро НБ РБ. (Китайские копии и копеечную ходячку — жестко отсеивай!).
2. Техника и приборы СССР / винтаж:
   - Редкая аудиотехника (усилители Бриг, Барк, Корвет, Одиссей, катушечники Олимп, Электроника, Союз, редкие вертушки).
   - Советские измерительные приборы (осциллографы, частотомеры, вольтметры) и радиодетали с содержанием драгметаллов (конденсаторы КМ, транзисторы с позолотой, разъемы СНП/РППМ).
   - Редкие фотоаппараты и светосильные объективы СССР (Гелиос-40, Юпитер, Мир, Киев, Зоркий, ФЭД ранних выпусков).
3. Часы и столовые приборы:
   - Механические часы СССР/царские (Полет, Слава, Ракета, Командирские, Океан, карманные Молния), корпуса с клеймом позолоты (Au, Au10, Au20) или из золота/серебра.
   - Столовое серебро, портсигары, подстаканники с клеймами (84 проба, 875, 916, 925).

ПРАВИЛА ФИЛЬТРАЦИИ:
- Отсеивай современный ширпотреб, массовую копеечную мелочь, дешевые бытовые приборы без ценности (обычные утюги, фены, советские телики массовых серий) и товары по завышенным ценам.
- Пропускай ТОЛЬКО если предмет стоит в РБ от 50 BYN и выше, а цена продавца заметно ниже рынка (потенциал заработка от 40–50 BYN) ИЛИ стоит цена «Договорная» / 0–5 BYN за явно дорогую старинную/драгоценную вещь.

Если лот реально ценный и выгодный, ответь СТРОГО по шаблону:
🏺 ЦЕННАЯ НАХОДКА!
Что это: [точное название, модель / год / предполагаемый металл или проба]
Цена продавца: [цена в BYN]
Реальный рынок РБ: [диапазон цены в BYN]
В чем ценность: [коллекционная редкость или драгметаллы + что проверить при покупке]

Если лот не подходит — ответь строго одним словом: МУСОР
"""

SEEN_FILE = "seen_ads.json"
client = genai.Client(api_key=GEMINI_API_KEY)

def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def save_seen(seen_set):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen_set)[-2000:], f)

def send_telegram(text, photo_url=None):
    try:
        if photo_url:
            url = f"https://telegram.org{TELEGRAM_TOKEN}/sendPhoto"
            data = {"chat_id": TELEGRAM_CHAT_ID, "photo": photo_url, "caption": text[:1024]}
        else:
            url = f"https://telegram.org{TELEGRAM_TOKEN}/sendMessage"
            data = {"chat_id": TELEGRAM_CHAT_ID, "text": text}
        requests.post(url, data=data, timeout=15)
    except Exception as e:
        print("Ошибка отправки в Telegram:", e)

def run_scan():
    seen_ads = load_seen()
    is_first_run = len(seen_ads) == 0

    for kufar_url in URLS_TO_CHECK:
        try:
            resp = requests.get(kufar_url, headers=HEADERS, timeout=15).json()
            ads = resp.get("ads", [])
        except Exception as e:
            print("Ошибка загрузки Куфара:", e)
            continue

        for ad in reversed(ads):
            ad_id = ad["ad_id"]
            if ad_id in seen_ads:
                continue
            seen_ads.add(ad_id)

            if is_first_run:
                continue

            title = ad.get("subject", "Без названия")
            raw_price = ad.get("price_byn", 0)
            price_text = f"{raw_price / 100} BYN" if raw_price else "Договорная"
            images = ad.get("images", [])
            
            if not images:
                continue

            body = ""
            for param in ad.get("ad_parameters", []):
                if param.get("p") == "body":
                    body = param.get("v", "")

            contents = [f"Заголовок: {title}\nЦена продавца: {price_text}\nОписание: {body}\n\n{PROMPT}"]
            first_photo_url = None
            
            for img in images[:3]:
                img_path = img.get("path")
                if not img_path:
                    continue
                img_url = f"https://kufar.by{img_path}"
                if not first_photo_url:
                    first_photo_url = img_url
                try:
                    img_bytes = requests.get(img_url, headers=HEADERS, timeout=15).content
                    contents.append(types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"))
                except Exception:
                    pass

            try:
                response = client.models.generate_content(model="gemini-2.5-flash", contents=contents)
                answer = response.text.strip()
                print(f"[{ad_id}] {title} ({price_text}) -> {answer[:40]}")

                if "ЦЕННАЯ НАХОДКА" in answer.upper():
                    link = f"https://kufar.by{ad_id}"
                    msg = f"{answer}\n\n🔗 {link}"
                    send_telegram(msg, first_photo_url)
                
                time.sleep(4.5)
            except Exception as e:
                print(f"Ошибка Gemini на {ad_id}:", e)
                time.sleep(5)

    save_seen(seen_ads)
    if is_first_run:
        send_telegram("✅ Поиск антиквариата, техники СССР и предметов с драгметаллами запущен через GitHub Actions!")

if __name__ == "__main__":
    run_scan()

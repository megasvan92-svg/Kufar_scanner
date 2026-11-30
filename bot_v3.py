import os
import json
import time
import urllib.parse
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

# Только Антиквариат и коллекционирование (4010)
CAT_IDS = ["4010"]

# Максимум проверок AI за один 10-минутный запуск
MAX_CHECKS = 25

# Точечные запросы по всем 8 категориям интересов
SEARCH_QUERIES = [
    # 1. Советские объективы и фототехника
    "гелиос", "юпитер-9", "рубинар", "зенитар", "мир-20", "мир-10",
    "зодиак-8", "пеленг", "таир-11", "телемар", "мто-11", "фотоаппарат ссср",
    # 2. Часы СССР и БССР
    "часы ссср", "луч позолот", "луч 2209", "луч 3055", "часы стрела",
    "часы океан", "штурманские", "восток амфибия", "командирские ссср",
    "ракета коперник", "ракета 24", "полет де люкс", "слава транзистор", "слава медицинские",
    # 3. Белорусский фарфор и стекло
    "минский фарфор", "мфз", "статуэтка зубр", "неман", "гутное стекло",
    "урановое стекло", "мурахвер", "мягкова",
    # 4. Фарфор ЛФЗ, Дулево и др.
    "лфз", "дулево", "конаково", "зик", "вербилки", "полонное", "фарфор ссср",
    # 5. Елочные игрушки
    "елочные игрушки ссср", "ёлочные игрушки ссср", "ватные игрушки",
    "игрушки на прищепке", "дрезденский картон",
    # 6. Аудиотехника и радиодетали
    "sharp gf", "sharp wq", "sharp vz", "panasonic rx", "national rx", "jvc rc",
    "магнитола 80", "бриг 001", "барк 001", "корвет", "кумир 001", "одиссей 010",
    "олимп 00", "электроника 004", "электроника та1", "электроника б1", "арктур 006",
    "радиодетали", "платы ссср",
    # 7. Значки и фалеристика
    "значок на винте", "ромб ссср", "отличник ркка", "почетный железнодорожник",
    "мастер спорта ссср", "ворошиловский стрелок", "осоавиахим",
    # 8. Раритетный LEGO
    "lego castle", "lego pirates", "lego space", "lego blacktron",
    "lego 60", "lego 62", "lego 8880", "lego 8480", "lego 8421", "boba fett", "darth revan"
]

# Локальный отсев мусора до вызова AI
STOP_WORDS = (
    "пластинк", "винил", "грампластинк", "кассет", "аудиокассет", "видеокассет", "vhs",
    "cd диск", "cd-диск", "cd диски", "dvd", "компакт-диск", "подставка для cd",
    "диски сд", "лицензионный cd", "mp3",
    "чехол", "защитное стекло", "кабель", "зарядное", "наушники", "airpods",
    "ремешок для", "браслет для", "mi band", "apple watch", "смарт", "smart",
    "коробка от", "пустая коробка", "инструкция от", "новодел", "реплика", "муляж",
    "bluetooth", "блютуз", "jbl ", "яндекс станция", "алиса", "сабвуфер",
    "автомагнитол", "силиконовый", "пластиковый контейнер", "сковорода", "кастрюля",
    "аналог лего", "совместим с лего", "bela", "lepin", "sluban"
)

# Исключения из стоп-слов
ALLOW_WORDS = (
    "магнитол", "бумбокс", "sharp", "panasonic", "national", "jvc",
    "б1-01", "корвет-003", "корвет-038", "арктур-006"
)

PROMPT = """Ты опытный антиквар, нумизмат, фалерист и оценщик винтажной техники СССР/импорта в Минске.
Проанализируй заголовок, описание, город и приложенные фото объявления.
Найди предметы с реальной коллекционной ценностью или содержанием драгметаллов по цене ниже рынка РБ (от 50 BYN и выше) или по цене Договорная из категорий:
1. Советские объективы: Гелиос-40, Гелиос-40-2, Юпитер-9 (белый, 15 лепестков), Рубинар 100/2.0, Зенитар 50/1.7, Зенитар-М 50/1.4, Мир-20М, Мир-10А, Зодиак-8, Пеленг 8/3.5, Таир-11 (белый, 20 лепестков), Телемар-22, МТО-11СА, экспортные (Helios, Jupiter, Tair), байонет Nikon F (буква Н, Гелиос-81Н), Киев-10/15, Алмаз, Олимпиада-80.
2. Часы СССР и БССР: Луч 2209 (23 камня, позолота AU10/AU20), Луч с каменным циферблатом (яшма, малахит, чароит), Луч с лунником, Луч-3055; хронографы Стрела (3017), Океан (3133), Штурманские (3133, 31659); Восток Амфибия Ушастая, НВЧ-30, Командирские Заказ МО СССР; Ракета Коперник, Балтика, Рекорд, 24 часа, для слепых; Полет Де Люкс (29 камней), Слава Транзистор, Слава Медицинские.
3. Белорусский фарфор и стекло: МФЗ (ранние клейма Минск + зубр или МФЗ синее/зеленое; В. Гаврилов, Белорусский танец, Лявониха, Юные гимнасты, Девочка с куклой, крупные Зубры, Мальчик с собакой, Рыбак, балерины, сервизы с орнаментом); стеклозавод Неман (цветное гутное стекло 1960-70-х, налепы, венецианская нить, В. Мурахвер, Л. Мягкова, С. Раудвеэ, дымчатое/кобальтовое/марганцевое/урановое стекло, стеклянные зубры, рыбы, птицы, медведи).
4. Фарфор ЛФЗ, Дулево и др.: ЛФЗ (клеймо Вне гр. или Made in USSR, агитфарфор 1920-30-х, сказки Пушкина/Бажова, Народы СССР, балерины Уланова, пионеры, пограничники); Дулево (А. Сотников, П. Кожин, Н. Малышева: Сокол, Гармонист, Чаепитие, Хозяйка Медной горы, Конь-огонь); Конаково (ЗиК), Вербилки, Киевский и Полонский заводы 1950-60-х.
5. Винтажные елочные игрушки: ватные 1930-50-х (дети, лыжники, красноармейцы, клоуны, Деды Морозы, Изокульт, Всекохудожник); стеклянные на прищепках (Чиполлино, Айболит, Сказка о царе Салтане, Конёк-Горбунок, Морозко, дирижабли СССР, космонавты, спутники, хоккеисты, кукуруза, самовары); дрезденский картон.
6. Аудиотехника, радиодетали, монеты, иконы: бумбоксы 80-х Sharp (GF-777/999/800/909/555, WQ, VZ), Panasonic/National (RX-7000/7200/5350/C100), JVC RC-M90, Sony CFS-99, Sanyo, Toshiba; советский Hi-Fi 0 и 1 класса (Бриг-001, Барк-001, Корвет 100У-068С, Кумир-001, Одиссей-У-010, Олимп-003/004/005, Электроника ТА1-003/004, Союз-110, Маяк-010, Вильма-102/104, Электроника Б1-01, Корвет-003/038, Арктур-006); радиодетали/платы с КМ и позолотой, ценные монеты, боны, старинные иконы.
7. Значки и фалеристика (ТОЛЬКО тяжелые латунь/томпак с горячей эмалью на винте!): ромбы вузов СССР до 1961 г. (15/16 лент, военные, мед, ж/д), Отличник РККА, Отличный пограничник/пулеметчик/танкист/снайпер, Почетный железнодорожник, Отличник соцсоревнования наркоматов, Мастер спорта СССР (номерной на винте), ранний ГТО на цепочке, Альпинист/Турист СССР, ОСОАВИАХИМ, ранний ДОСААФ, МОПР, Ворошиловский стрелок.
8. Конструкторы LEGO (снятые с производства 1978-2008 гг., MISB или комплект с инструкцией): Castle (6080, 6085, 6086, 6074, Forestmen, Wolfpack), Pirates (6285, 6286, 6277, 6276), Space (Classic Space, Blacktron, M-Tron, Ice Planet 2002, арт. 928, 6989, 6983), Star Wars (ранние 1999-2008, минифигурки Cloud City Boba Fett с принтом на руках, Darth Revan, Queen Amidala, джедаи со светящимися мечами), Technic (8880, 8480, 8421).

Отсеивай современный масс-маркет, дешевые алюминиевые значки на булавке, обычные CD/DVD/пластинки, современную технику, обычную посуду, массовые шары 80-х и копии.
Если лот ценный, ответь строго по шаблону:
🏺 ЦЕННАЯ НАХОДКА!
Что это: [название, модель, год, металл/клеймо/артикул]
Цена продавца: [цена]
Реальный рынок РБ: [диапазон в BYN]
В чем ценность: [редкость, детали по фото или драгметаллы]
Если не подходит — ответь одним словом: МУСОР"""

client = genai.Client(api_key=GEMINI_KEY, http_options={"api_version": "v1beta", "timeout": 25000})


def build_urls():
    urls = [BASE + f"cat={c}&lang=ru&size=20&sort=lst.d" for c in CAT_IDS]
    for q in SEARCH_QUERIES:
        urls.append(BASE + f"lang=ru&query={urllib.parse.quote(q)}&size=10&sort=lst.d")
    return urls


def is_junk_title(title):
    t = title.lower()
    if any(w in t for w in ALLOW_WORDS):
        return False
    return any(w in t for w in STOP_WORDS)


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
                try:
                    contents.append(types.Part.from_bytes(data=requests.get(pu, timeout=8).content, mime_type="image/jpeg"))
                except Exception:
                    pass
            ans = ask_ai(contents, models)
            if ans:
                seen.add(ad_id)
                checked += 1
                print(f"Ad {ad_id} ({title[:25]}) -> {ans[:30]}", flush=True)
                if "МУСОР" not in ans.upper() and "ЦЕННАЯ НАХОДКА" in ans.upper():
                    send_tg(f"{ans}\n📍 Город: {city}\n🔗 Ссылка: {link}", photo=photos[0] if photos else None)
            time.sleep(1.5)

    with open("seen_ads.json", "w", encoding="utf-8") as f:
        json.dump(list(seen)[-4000:], f, ensure_ascii=False)


if __name__ == "__main__":
    main()

import os
import json
import time
import random
import logging
import requests
from typing import List, Dict, Any, Optional
from google import genai
from google.genai import types

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("KufarScanner")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

SEEN_FILE = "seen_ads.json"
MAX_SEEN_IDS = 15000
MAX_PRICE_BYN = 500
MAX_AI_CHECKS = 35
QUERIES_PER_RUN = 35

KUFAR_API_URL = "https://api." + "kufar.by/search-api/v2/search/rendered-paginated"
KUFAR_ITEM_URL = "https://www." + "kufar.by/item/"
KUFAR_IMG_URL = "https://rms." + "kufar.by/v1/gallery/"

STOP_WORDS = [
    "винил", "пластинк", "грампластинк", "кассет", "аудиокассет", "видеокассет",
    "cd", "dvd", "mp3", "диск", "диски", "блюрей", "blu-ray",
    "прокат", "аренда", "ремонт", "скупка", "скупаю", "куплю", "покупаю",
    "приобрету", "приму в дар", "ищу", "оценка", "реставрация", "обмен на",
    "новодел", "копия", "реплика", "муляж", "икеа", "ikea", "luminarc",
    "люминарк", "фикс прайс", "fix price", "aliexpress", "алиэкспресс",
    "современн", "новый в упаковке", "китайск",
    "чехол", "зарядка", "зарядное", "блок питания", "батарейк", "аккумулятор",
    "ремешок", "браслет для", "стекло защитное", "коробка от", "пустая коробка",
    "инструкция от", "паспорт от", "пульт ду", "кабель", "переходник",
    "кастрюл", "сковород", "тарелка суповая", "кружка пивная", "банка стеклянная",
    "бутылка пустая", "одежда", "обувь", "куртка", "джинсы", "коляска", "кроватка",
    "котенок", "щенок", "в добрые руки", "собака", "труба", "арматура", "кирпич",
    "отдам даром", "отдам бесплатно", "в дар", "за шоколадку", "за сок",
    "за вкусняшку", "самовывоз даром", "бесплатно отдам"
]

ALLOW_WORDS = [
    "sharp", "panasonic", "national", "jvc", "victor", "aiwa",
    "akai", "technics", "sansui", "nakamichi", "marantz", "denon", "onkyo",
    "grundig", "telefunken", "олимп", "электроника", "корвет", "бриг",
    "одиссей", "радиотехника", "вега", "маяк", "ростов", "союз", "илеть",
    "санда", "орбита", "амфитон", "кумир", "эстония", "фестиваль", "ригонда",
    "симфония", "спидола", "вэф"
]

SEARCH_QUERIES = [
    "Carl Zeiss", "объектив Zeiss", "Nikkor", "Leica", "Angenieux",
    "объектив Мир", "Гелиос-40", "Гелиос 40", "Hasselblad", "фотоаппарат Nikon",
    "фотоаппарат Зенит", "фотоаппарат Ленинград", "фотоаппарат ФТ", "Фотоснайпер",
    "фотоаппарат Киев", "дальномерный фотоаппарат", "объектив СССР", "старый фотоаппарат",

    "часы Стрела", "Штурманские", "часы Амфибия", "часы Восток", "Полет Де Люкс",
    "часы Космос", "часы Ракета", "часы Луч", "Луч однострелочник", "часы Заря",
    "часы Минск", "часы Вымпел", "хронограф СССР", "золотые часы СССР",
    "часы позолоченные", "секундомер СССР", "кировские часы", "часы СССР",

    "МФЗ", "минский фарфор", "Зубр фарфор", "Лявониха", "Девочка с куклой",
    "Юный хоккеист", "Нестерка", "Павлинка", "Добруш фарфор", "Телеханы",
    "стекло Неман", "неманская нить", "Мурахвер", "Мягкова", "урановое стекло",
    "накладной хрусталь", "цветное стекло СССР",

    "ЛФЗ", "агитфарфор", "статуэтка ЛФЗ", "Дулево", "Сотников фарфор",
    "Кожин фарфор", "Малышева фарфор", "Уланова фарфор", "статуэтка фарфор СССР",
    "фарфор СССР", "скульптура фарфор", "кузнецовский фарфор",

    "магнитола Sharp", "магнитола National", "магнитофон Олимп", "усилитель Бриг",
    "катушечный магнитофон", "подстаканник серебро", "серебро 84", "портсигар серебро",
    "бронза статуэтка", "каслинское литье", "самовар угольный", "знак СССР",
    "икона старинная"
]
SYSTEM_PROMPT = """
Ты — ведущий эксперт-антиквар, букинист и оценщик винтажа в Беларуси и СНГ.
Все расчеты и оценки проводи строго в белорусских рублях (BYN).
Твоя задача — проанализировать объявление с Kufar (заголовок, описание, цену и прикрепленное фото) и вынести вердикт.

ЦЕЛЕВЫЕ КАТЕГОРИИ ПОИСКА:
1. Редкие объективы и фотокамеры:
   - Carl Zeiss Planar 50/0.7, Nikkor 6/2.8, Leica Noctilux 50/1.2, Canon EF 1200/5.6L, Zeiss Apo Sonnar 1700/4, Angenieux 50/1.5 S21, Мир-1А 37/2.8, Гелиос-40 (белый, резьба М39).
   - Камеры: Leica 0-Series, Luxus II, Doryu 2-16, Hasselblad 500EL Data, Nikon SP Black, Зенит 1952 (ниточный), Ленинград (пружинный), ФТ-2, Фотоснайпер ФС-2, Киев-10, Киев-15 и другая редкая оптика.
2. Часы СССР и БССР:
   - Стрела 3017, Штурманские (1949–1953), Амфибия НВЧ-30 («Ушастая»), Полет Де Люкс (29 камней, золото 583 / гильоше), Космос, Ракета-Амфибия, Восток Прецизионные 2809.
   - БССР: Луч 2209 (ранний тонкий 2.9 мм, цветные циферблаты / золото), Луч 3055 (электромеханика), Луч однострелочник, Заря/Минск 50-х годов, Вымпел 2209.
   - Важные критерии: аутентичность («не котлета», родные стрелки и корпус), клеймо ромб с буквой «М», надпись «Сделано в СССР», состояние NOS, наличие паспорта/коробки, дарственные гравировки.
3. Белорусский фарфор и стекло:
   - МФЗ (Минский фарфоровый завод) 50–60-х годов: «Зубр», «Лявониха», «Девочка с куклой», «Юный хоккеист», «Нестерка», «Павлинка», кобальт/люстр, юбилейные вазы.
   - ДФЗ Добруш (особенно раннее клеймо — голова зубра), Телеханы.
   - Стеклозавод «Неман»: «неманская нить», сульфидно-цинковое стекло (В. Мурахвер, Л. Мягкова), гутное стекло, период Столле / «Niemen» (1883–1939), урановое стекло.
   - Борисовский хрустальный завод (БХЗ): двухслойный накладной хрусталь.
4. Фарфор СССР:
   - ЛФЗ (клеймо «Вне гр.», «Made in USSR», красное/синее клеймо): агитфарфор, сказки Пушкина и Бажова, серия «Народы СССР», балерина Уланова, пионеры, пограничники.
   - Дулево (скульпторы Сотников, Кожин, Малышева: «Сокол», «Гармонист», «Чаепитие» и др.).
5. Винтажный Hi-Fi и прочий ценный антиквариат:
   - Топовые винтажные магнитолы и катушечники (Sharp, Panasonic, National, JVC, Олимп, Электроника, Корвет, Бриг), дореволюционное серебро (84 проба), каслинское чугунное литье, редкие знаки и награды.

ГЛАВНОЕ ПРАВИЛО ОТБОРА (РЕЖИМ 2 — ХАНТИНГ):
Ставь "pass": true ТОЛЬКО ЕСЛИ выполняется одно из двух условий:
А) Реальная рыночная цена данного предмета в РБ и СНГ (ориентир: Авито, Мешок, аукционы в пересчете на BYN) МИНИМУМ В 2 РАЗА ВЫШЕ цены продавца, при этом рыночная стоимость предмета составляет от 50 BYN и выше.
Б) Цена продавца не указана («Договорная») или стоит символическая цена (1–5 BYN), а сам предмет является подлинным, редким и востребованным антиквариатом или коллекционным лотом из целевых категорий с рыночной ценой от 50 BYN.

ЖЕСТКИЕ ЗАПРЕТЫ (ВСЕГДА СТАВЬ "pass": false):
- Раздел «Отдам даром», бесплатная раздача старых вещей, бытовой хлам.
- Современный ширпотреб, новоделы, китайские копии, реплики.
- Часы-«котлеты» (сборная солянка из неродных деталей) или убитый хлам без ценности.
- Объявления с рыночной или завышенной ценой (где нет минимум двукратного запаса по марже).

Отвечай СТРОГО в формате валидного JSON без markdown-оберток:
{
  "pass": true или false,
  "category": "Номер и название категории",
  "title_clean": "Точное атрибутированное название предмета",
  "est_market_byn": "Оценка реального рынка в BYN (например: 300–450 BYN)",
  "authenticity_notes": "Заметки по клеймам, состоянию, оригинальности деталей по фото",
  "reason": "Краткое обоснование маржи или причина отклонения"
}
"""


def load_seen_ads() -> List[str]:
    if not os.path.exists(SEEN_FILE):
        return []
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return [str(item) for item in data]
    except Exception as e:
        logger.error(f"Ошибка чтения {SEEN_FILE}: {e}")
    return []


def save_seen_ads(seen_list: List[str]) -> None:
    unique_ordered = list(dict.fromkeys(seen_list))
    trimmed = unique_ordered[-MAX_SEEN_IDS:]
    try:
        with open(SEEN_FILE, "w", encoding="utf-8") as f:
            json.dump(trimmed, f, ensure_ascii=False, indent=2)
        logger.info(f"База {SEEN_FILE} сохранена (записей: {len(trimmed)})")
    except Exception as e:
        logger.error(f"Ошибка записи {SEEN_FILE}: {e}")


def is_ad_valid_locally(ad: Dict[str, Any], title: str, body: str, price_byn: int) -> bool:
    cat_id = str(ad.get("category", ""))
    if cat_id == "17010":
        return False

    for param in ad.get("ad_parameters", []):
        p_name = param.get("p")
        p_val = str(param.get("v", "")).lower()
        if p_name == "gift" and p_val in ("1", "true"):
            return False

    if price_byn > MAX_PRICE_BYN:
        return False

    full_text = f"{title} {body}".lower()

    gift_triggers = (
        "отдам даром", "отдам бесплатно", "в дар", "даром отдам",
        "за шоколадку", "за сок", "за вкусняшку", "самовывоз бесплатно"
    )
    if any(trigger in full_text for trigger in gift_triggers):
        return False

    has_allow = any(allow_word in full_text for allow_word in ALLOW_WORDS)
    if not has_allow:
        if any(stop_word in full_text for stop_word in STOP_WORDS):
            return False

    return True


def fetch_kufar_page(params: Dict[str, Any]) -> List[Dict[str, Any]]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json"
    }
    try:
        response = requests.get(KUFAR_API_URL, params=params, headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()
        return data.get("ads", [])
    except Exception as e:
        logger.warning(f"Ошибка запроса Kufar ({params}): {e}")
        return []
def extract_first_photo(ad: Dict[str, Any]) -> Optional[str]:
    images = ad.get("images") or []
    if not images or not isinstance(images, list):
        return None
    first_img = images
    if isinstance(first_img, dict):
        path = first_img.get("path")
        if path:
            return f"{KUFAR_IMG_URL}{path}"
    return None


def collect_candidates(seen_set: set) -> List[Dict[str, Any]]:
    raw_ads_map: Dict[str, Dict[str, Any]] = {}

    logger.info("Сканирование категории cat=4010 (Антиквариат)...")
    cat_ads = fetch_kufar_page({"cat": "4010", "lang": "ru", "size": "60"})
    for ad in cat_ads:
        ad_id = str(ad.get("ad_id") or "")
        if ad_id:
            raw_ads_map[ad_id] = ad

    shuffled_queries = SEARCH_QUERIES.copy()
    random.shuffle(shuffled_queries)
    selected_queries = shuffled_queries[:QUERIES_PER_RUN]

    logger.info(f"Выполнение {len(selected_queries)} точечных запросов...")
    for query in selected_queries:
        ads = fetch_kufar_page({"query": query, "lang": "ru", "size": "25"})
        for ad in ads:
            ad_id = str(ad.get("ad_id") or "")
            if ad_id:
                raw_ads_map[ad_id] = ad
        time.sleep(0.35)

    candidates: List[Dict[str, Any]] = []
    for ad_id, ad in raw_ads_map.items():
        if ad_id in seen_set:
            continue

        title = (ad.get("subject") or "").strip()
        body = (ad.get("body_short") or "").strip()

        raw_price = ad.get("price_byn")
        if raw_price and str(raw_price).isdigit():
            price_byn = int(raw_price) // 100
        else:
            price_byn = 0

        if not is_ad_valid_locally(ad, title, body, price_byn):
            continue

        candidates.append({
            "ad_id": ad_id,
            "title": title,
            "body": body,
            "price_byn": price_byn,
            "url": f"{KUFAR_ITEM_URL}{ad_id}",
            "photo": extract_first_photo(ad)
        })

    random.shuffle(candidates)
    return candidates


def discover_gemini_models(client: genai.Client) -> List[str]:
    flash_lite_models = []
    flash_models = []

    try:
        for model in client.models.list():
            name = model.name.replace("models/", "")
            if "flash-lite" in name and "tts" not in name and "audio" not in name:
                flash_lite_models.append(name)
            elif "flash" in name and "8b" not in name and "tts" not in name and "audio" not in name:
                flash_models.append(name)
    except Exception as e:
        logger.warning(f"Не удалось получить список моделей через API: {e}")

    flash_lite_models.sort(reverse=True)
    flash_models.sort(reverse=True)

    combined = flash_lite_models + flash_models
    if not combined:
        combined = ["gemini-2.5-flash-lite", "gemini-2.5-flash"]

    return list(dict.fromkeys(combined))


def download_image_bytes(photo_url: str) -> Optional[bytes]:
    try:
        resp = requests.get(photo_url, timeout=10)
        if resp.status_code == 200 and resp.content:
            return resp.content
    except Exception as e:
        logger.debug(f"Не удалось скачать фото {photo_url}: {e}")
    return None


def evaluate_ad_with_ai(
    client: genai.Client,
    models: List[str],
    item: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    price_label = f"{item['price_byn']} BYN" if item["price_byn"] > 0 else "Договорная"
    user_prompt = (
        f"Заголовок объявления: {item['title']}\n"
        f"Описание продавца: {item['body'] if item['body'] else 'Без описания'}\n"
        f"Цена продавца: {price_label}\n\n"
        f"Проанализируй лот и фото (если прикреплено). Верни ответ строго в JSON."
    )

    contents: List[Any] = [user_prompt]
    if item["photo"]:
        img_bytes = download_image_bytes(item["photo"])
        if img_bytes:
            contents.append(
                types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg")
            )

    for model_name in models:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    temperature=0.15
                )
            )
            raw_text = response.text.strip()
            return json.loads(raw_text)
        except Exception as e:
            err_msg = str(e)
            if any(code in err_msg for code in ("404", "429", "503", "RESOURCE_EXHAUSTED")):
                logger.warning(f"Модель {model_name} вернула ошибку ({err_msg[:45]}...), переключаюсь...")
                time.sleep(1)
                continue
            else:
                logger.error(f"Критическая ошибка модели {model_name}: {e}")
                break

    return None


def escape_html(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def send_telegram_alert(item: Dict[str, Any], ai_data: Dict[str, Any]) -> None:
    clean_token = TELEGRAM_TOKEN.removeprefix("bot").strip()
    price_label = f"{item['price_byn']} BYN" if item["price_byn"] > 0 else "Договорная"
    title_clean = escape_html(ai_data.get("title_clean", item["title"]))
    category = escape_html(ai_data.get("category", "Антиквариат"))
    est_market = escape_html(ai_data.get("est_market_byn", "н/д"))
    auth_notes = escape_html(ai_data.get("authenticity_notes", ""))
    reason = escape_html(ai_data.get("reason", ""))

    caption = (
        f"🔥 <b>{title_clean}</b>\n"
        f"📂 <i>{category}</i>\n\n"
        f"💰 <b>Цена продавца:</b> {price_label}\n"
        f"📈 <b>Оценка рынка:</b> {est_market}\n"
    )
    if auth_notes:
        caption += f"🔍 <b>Детали/клейма:</b> {auth_notes}\n"
    caption += (
        f"💡 <b>Вывод:</b> {reason}\n\n"
        f"🔗 {item['url']}"
    )

    tg_host = "https://api." + "telegram.org/bot" + clean_token

    if item["photo"]:
        photo_endpoint = f"{tg_host}/sendPhoto"
        payload = {
            "chat_id": TELEGRAM_CHAT_ID,
            "photo": item["photo"],
            "caption": caption[:1024],
            "parse_mode": "HTML"
        }
        try:
            resp = requests.post(photo_endpoint, data=payload, timeout=15)
            if resp.status_code == 200:
                logger.info(f"Отправлен лот с фото: {item['ad_id']}")
                return
            else:
                logger.warning(f"Telegram sendPhoto вернул {resp.status_code}: {resp.text}")
        except Exception as e:
            logger.warning(f"Ошибка отправки фото в Telegram: {e}")

    msg_endpoint = f"{tg_host}/sendMessage"
    msg_payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": caption,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    try:
        resp = requests.post(msg_endpoint, data=msg_payload, timeout=15)
        if resp.status_code == 200:
            logger.info(f"Отправлен лот текстом: {item['ad_id']}")
        else:
            logger.error(f"Telegram sendMessage вернул {resp.status_code}: {resp.text}")
    except Exception as e:
        logger.error(f"Ошибка отправки сообщения в Telegram: {e}")


def main() -> None:
    if not GEMINI_API_KEY or not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        logger.error("Не заданы обязательные секреты (GEMINI_API_KEY, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID).")
        return

    seen_list = load_seen_ads()
    seen_set = set(seen_list)
    logger.info(f"Загружено просмотренных ID: {len(seen_set)}")

    candidates = collect_candidates(seen_set)
    logger.info(f"Новых кандидатов после локального предфильтра: {len(candidates)}")

    if not candidates:
        logger.info("Новых объявлений для проверки нет. Завершение работы.")
        return

    client = genai.Client(
        api_key=GEMINI_API_KEY,
        http_options={"api_version": "v1beta"}
    )
    models = discover_gemini_models(client)
    logger.info(f"Пул моделей для ротации: {models}")

    checks_done = 0
    hits_found = 0

    for item in candidates:
        if checks_done >= MAX_AI_CHECKS:
            logger.info(f"Достигнут лимит проверок за запуск ({MAX_AI_CHECKS}).")
            break

        ad_id = item["ad_id"]
        seen_list.append(ad_id)
        seen_set.add(ad_id)
        checks_done += 1

        logger.info(f"[{checks_done}/{MAX_AI_CHECKS}] Проверка ID {ad_id}: {item['title'][:50]}...")
        ai_result = evaluate_ad_with_ai(client, models, item)

        if ai_result and ai_result.get("pass") is True:
            hits_found += 1
            send_telegram_alert(item, ai_result)
            time.sleep(1.0)

        time.sleep(1.5)

    save_seen_ads(seen_list)
    logger.info(f"Цикл завершен. Проверено AI: {checks_done}, найдено лотов: {hits_found}.")


if __name__ == "__main__":
    main()

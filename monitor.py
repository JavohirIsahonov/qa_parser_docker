
import os
from dotenv import load_dotenv
import json
import re
import asyncio
import logging
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from nltk.stem.snowball import SnowballStemmer

# Загрузка конфигурации и .env
CONFIG_FILE = os.path.join("data", "config.json")
ENV_FILE = os.path.join("data", ".env")

# Загружаем переменные окружения только из data/.env
load_dotenv(ENV_FILE)

api_id_str = os.getenv("API_ID")
api_hash = os.getenv("API_HASH")
string_session = os.getenv("STRING_SESSION")

if not api_id_str or not api_id_str.isdigit():
    print("❌ API_ID не найден или не является числом. Проверьте data/.env и убедитесь, что строка выглядит как API_ID=23233069")
    exit(1)
api_id = int(api_id_str)

if not all([api_id, api_hash, string_session]):
    print("❌ Отсутствуют переменные окружения. Сначала запустите cli_parser.py")
    exit(1)

# Загрузка source/destination чатов
if not os.path.exists(CONFIG_FILE):
    print("❌ Отсутствует config.json. Сначала запустите cli_parser.py")
    exit(1)

with open(CONFIG_FILE, "r", encoding="utf-8") as f:
    config = json.load(f)
    source_chats = config["source_chats"]
    destination_chat = config["destination_chat"]

# Настройка логов
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    filename="logs/monitor.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    encoding="utf-8"
)
logger = logging.getLogger(__name__)

# Ключевые слова для поиска
keywords = [
    "qa", "QA", "SDET", "тестировщик", "тестировщики", "автоматизация",
    "sdet", "aqa", "testing", "нагрузочное", "нагрузочник", "AQA",
    "автоматизация тестирования"
]

# Ключевые слова для поиска (расширяем на все вакансии)
vacancy_keywords = [
    # Вакансии, профессии, должности (рус, англ, узб)
    "вакансия", "работа", "job", "position", "remote", "удаленно", "офис", "full-time", "part-time",
    "junior", "middle", "senior", "стажировка", "intern", "интернатура", "разработчик", "developer",
    "qa", "QA", "SDET", "тестировщик", "тестировщики", "автоматизация", "sdet", "aqa", "testing",
    "нагрузочное", "нагрузочник", "AQA", "автоматизация тестирования", "аналитик", "analyst", "manager",
    "менеджер", "product", "project", "pm", "teamlead", "тимлид", "lead", "лид", "designer", "дизайнер",
    "frontend", "backend", "fullstack", "python", "java", "c#", "c++", "golang", "php", "js", "javascript",
    "typescript", "devops", "админ", "администратор", "support", "поддержка", "бизнес-аналитик",
    # IT
    "frontend", "backend", "fullstack", "mobile", "ios", "android", "unity", "1c", "data scientist", "ml engineer",
    "ai", "ml", "data analyst", "data engineer", "big data", "cloud", "blockchain", "game dev", "gamedev",
    # Дизайн, маркетинг, контент
    "дизайнер", "designer", "ui", "ux", "motion", "illustrator", "копирайтер", "copywriter", "smm", "маркетолог", "marketing",
    "seo", "pr", "content", "контент", "редактор", "editor", "журналист", "journalist",
    # Менеджмент, продажи, финансы
    "менеджер", "manager", "sales", "продажи", "продакт", "product", "project", "pm", "account", "аккаунт",
    "директор", "director", "руководитель", "lead", "лид", "teamlead", "тимлид", "scrum", "agile",
    "бухгалтер", "accountant", "финансист", "finance", "экономист", "economist", "hr", "рекрутер", "recruiter",
    # Администрация, поддержка
    "администратор", "administrator", "support", "поддержка", "оператор", "operator", "секретарь", "secretary",
    # Наука, образование, медицина, юриспруденция
    "учитель", "teacher", "преподаватель", "lecturer", "врач", "doctor", "медсестра", "nurse", "юрист", "lawyer",
    # Логистика, производство, рабочие
    "логист", "logist", "водитель", "driver", "курьер", "courier", "рабочий", "worker", "инженер", "engineer",
    # Узбекский язык (кириллица и латиница)
    "иш", "vakansiya", "vakansiyalar", "ish", "ishchi", "ishchilar", "bo'sh ish o'rni", "ish o‘rni", "ish joyi",
    "иш жойи", "ишчи", "ишчилар", "бўш иш ўрни", "вакансиялар", "резюме", "резюмеси", "резюмелар",
    "ish topish", "ish qidirish", "ish taklifi", "ish takliflari", "ishga taklif", "ishga joylashish",
    "иш топиш", "иш қидириш", "иш таклифи", "иш таклифлари", "ишга таклиф", "ишга жойлашиш",
    # Узбекские профессии (латиница)
    "dasturchi", "dizayner", "hisobchi", "muhandis", "o'qituvchi", "shifokor", "yurist", "haydovchi", "logist", "operator",
    # Узбекские профессии (кириллица)
    "дастурчи", "дизайнер", "ҳисобчи", "муҳандис", "ўқитувчи", "шифокор", "юрист", "ҳайдовчи", "логист", "ROP", "оператор"
]

# Стеммеры
stemmer_ru = SnowballStemmer("russian")
stemmer_en = SnowballStemmer("english")

def stem_word(word):
    try:
        return stemmer_ru.stem(word.lower())
    except:
        return stemmer_en.stem(word.lower())

# Telegram клиент
client = TelegramClient(StringSession(string_session), api_id, api_hash)

@client.on(events.NewMessage(chats=source_chats))
async def handler(event):
    text = event.raw_text
    if not text:
        return

    words = re.findall(r"\w+", text.lower())
    stems = {stem_word(w) for w in words}

    # Проверяем, содержит ли текст ключевые слова для вакансий
    if any(kw.lower() in text.lower() for kw in vacancy_keywords):
        link = None
        if event.chat.username:
            link = f"https://t.me/{event.chat.username}/{event.id}"
        else:
            link = "(Ссылка недоступна — приватный канал)"

        message_to_send = (
            f"📢 Новая вакансия найдена!\n\n"
            f"Чат: {event.chat.title}\n"
            f"Ссылка: {link}\n\n"
            f"Текст:\n{text[:4000]}"
        )

        # Ссылки на вложения (фото, документы, файлы)
        attachments = []
        if event.message.media:
            # Фото
            if hasattr(event.message.media, 'photo') and event.message.media.photo:
                try:
                    photo = await event.message.download_media(file=bytes)
                    # В реальном боте лучше загружать в облако и давать ссылку, здесь просто пометка
                    attachments.append("[photo]")
                except Exception:
                    attachments.append("[photo]")
            # Документы
            if hasattr(event.message.media, 'document') and event.message.media.document:
                try:
                    doc = await event.message.download_media(file=bytes)
                    attachments.append("[document]")
                except Exception:
                    attachments.append("[document]")
            # Прочие медиа
            if hasattr(event.message.media, 'webpage') and event.message.media.webpage:
                attachments.append("[webpage]")

        vacancy_json = {
            "source": event.chat.title,
            "source_id": getattr(event.chat, 'id', None),
            "source_username": getattr(event.chat, 'username', None),
            "message_id": event.id,
            "date": event.date.isoformat() if hasattr(event, 'date') else None,
            "link": link,
            "text": text[:4000],
            "attachments": attachments if attachments else None
        }

        # Удаляем attachments если их нет
        if not attachments:
            vacancy_json.pop("attachments")

        # Оборачиваем в тройные кавычки json
        json_message = f"```\n{json.dumps(vacancy_json, ensure_ascii=False, indent=2)}\n```"
        await client.send_message(destination_chat, json_message)
        logger.info(f"JSON публикация из {event.chat.title} — {link}")

async def main():
    logger.info("🚀 Старт мониторинга...")
    async with client:
        if not await client.is_user_authorized():
            logger.error("❌ Пользователь не авторизован.")
            return
        await client.run_until_disconnected()

if __name__ == "__main__":
    print("Мониторинг вакансий запущен!")
    asyncio.run(main())
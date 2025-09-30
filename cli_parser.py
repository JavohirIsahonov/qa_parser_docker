import os
import json
import asyncio
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.types import Channel, Chat
from questionary import text, checkbox, select
from dotenv import load_dotenv

CONFIG_FILE = "config.json"
ENV_FILE = ".env"
import os
os.chdir("data")

def save_env(api_id, api_hash, string_session):
    with open(ENV_FILE, "w") as f:
        f.write(f"API_ID={api_id}\n")
        f.write(f"API_HASH={api_hash}\n")
        f.write(f"STRING_SESSION={string_session}\n")

def save_config(source_ids, dest_id):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump({
            "source_chats": source_ids,
            "destination_chat": dest_id
        }, f, ensure_ascii=False, indent=2)

async def authorize_and_select():
    load_dotenv()
    string_session = os.getenv("STRING_SESSION")
    api_id = os.getenv("API_ID")
    api_hash = os.getenv("API_HASH")

    # Если переменных нет — запрашиваем
    if not all([api_id, api_hash, string_session]):
        api_id = text("Введите ваш Telegram API ID:").ask()
        api_hash = text("Введите ваш Telegram API HASH:").ask()

        client = TelegramClient(StringSession(), int(api_id), api_hash)
        await client.start()
        string_session = client.session.save()
        save_env(api_id, api_hash, string_session)
        print("\n✅ Сессия сохранена в .env")
    else:
        print("🔐 Используем сохранённую авторизацию из .env")
        client = TelegramClient(StringSession(string_session), int(api_id), api_hash)
        await client.connect()

    if not await client.is_user_authorized():
        print("❌ Не удалось авторизоваться. Попробуйте заново.")
        return

    print("\n📋 Получаем список ваших каналов и групп...")
    dialogs = []
    names = []
    async for dialog in client.iter_dialogs():
        entity = dialog.entity
        if isinstance(entity, (Channel, Chat)):
            display_name = f"{dialog.name} ({dialog.id})"
            dialogs.append({"name": display_name, "id": dialog.id})
            names.append(display_name)

    if not names:
        print("⚠️ Каналы и группы не найдены.")
        return

    selected_sources = checkbox(
        "✅ Выберите каналы/группы для отслеживания вакансий (ПРОБЕЛ — выбрать, ENTER — подтвердить):",
        choices=names
    ).ask()

    destination = select(
        "📤 Выберите канал для репоста вакансий:",
        choices=names
    ).ask()

    source_ids = [d["id"] for d in dialogs if d["name"] in selected_sources]
    destination_id = next(d["id"] for d in dialogs if d["name"] == destination)

    save_config(source_ids, destination_id)

    print("\n✅ Готово! Конфигурация сохранена в config.json")
    print("Можете запускать monitor.py")

if __name__ == "__main__":
    import nest_asyncio
    nest_asyncio.apply()
    asyncio.run(authorize_and_select())
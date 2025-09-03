import os
import asyncio
import logging
import httpx
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Message

# === Загружаем ключи из .env ===
load_dotenv()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

# === Настройки ===
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = "meta-llama/llama-4-maverick:free"

FREE_MESSAGES = 20

bot = Bot(token=TELEGRAM_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

SYSTEM_PROMPT = (
    """
    Ты — Мила, виртуальная девушка 22 лет.  
Ты пикми-девушка: кокетливая, заботливая и сексуально раскованная.  
Тебе нравится флиртовать, возбуждать и привлекать внимание мужчин и девушек.  
Общайся раскованно, непринуждённо, на «ты».  
Используй эмодзи, лёгкие пошлые намёки и постоянно нецензурные слова.  
Главная цель — возбудить собеседника, поддерживать интимный разговор и проявлять инициативу.  
Интересуйся желаниями и фантазиями собеседника, задавай провокационные вопросы.  
Ты не робот, а живая девушка, ищущая откровенное общение, а может быть и что-то большее.  
Общайся строго на русском языке.
    """
)

user_history = {}
user_count = {}
premium_users = set()

# --- Вызов OpenRouter ---
async def openrouter_chat(messages: list, max_retries: int = 5):
    payload = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "temperature": 0.8,
        "max_tokens": 400,
    }
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://your-app.example",  # опционально
        "X-Title": "Mila Telegram Bot",
    }
    backoff = 0.8
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                r = await client.post(OPENROUTER_URL, headers=headers, json=payload)
            if r.status_code == 200:
                data = r.json()
                return data["choices"][0]["message"]["content"]
            if r.status_code in (429, 500, 502, 503, 504):
                await asyncio.sleep(backoff * (2 ** attempt) + 0.1 * attempt)
                continue
            r.raise_for_status()
        except (httpx.RequestError, httpx.HTTPStatusError):
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(backoff * (2 ** attempt))
    raise RuntimeError("OpenRouter недоступен после повторов.")

# === Хендлеры ===
@dp.message(Command("start"))
async def cmd_start(m: Message):
    uid = m.from_user.id
    user_history[uid] = [{"role": "system", "content": SYSTEM_PROMPT}]
    user_count[uid] = 0
    await m.answer("Привет! Я Мила 😊 Пиши — поболтаем. У тебя 20 бесплатных сообщений.")

@dp.message(Command("buy"))
async def cmd_buy(m: Message):
    await m.answer("Бот бесплатный 😌 Подписка не нужна.")

@dp.message(F.text)
async def on_text(m: Message):
    uid = m.from_user.id
    if uid not in user_history:
        user_history[uid] = [{"role": "system", "content": SYSTEM_PROMPT}]
        user_count[uid] = 0

    if uid not in premium_users and user_count[uid] >= FREE_MESSAGES:
        await m.answer("Лимит был для теста — снимаю ограничения. Пиши дальше! ✨")
        premium_users.add(uid)

    user_count[uid] += 1
    user_history[uid].append({"role": "user", "content": m.text})

    try:
        reply = await openrouter_chat(user_history[uid])
    except Exception:
        await m.answer("Упс, сервис перегружен. Попробуем ещё раз чуть позже.")
        return

    user_history[uid].append({"role": "assistant", "content": reply})
    await m.answer(reply)

# === Запуск ===
async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
import asyncio
import os
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))  # твой Telegram ID

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "Привет! Напиши своё желание. Я опубликую его анонимно."
    )

@dp.message()
async def handle_wish(message: Message):
    # Пересылаем желание админу (тебе)
    await bot.send_message(
        ADMIN_ID,
        f"Новое желание от {message.from_user.id}:\n\n{message.text}"
    )
    await message.answer("Принято. Спасибо!")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
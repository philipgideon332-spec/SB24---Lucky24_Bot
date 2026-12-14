import datetime as dt
import logging
import os
import random
import sqlite3
from zoneinfo import ZoneInfo

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import Forbidden, TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

from words import WORDS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # keeps the token out of the logs

TOKEN = os.environ["BOT_TOKEN"]
TZ = ZoneInfo(os.getenv("TIMEZONE", "Africa/Lagos"))
HOUR = int(os.getenv("DAILY_HOUR", "8"))
# Railway sets RAILWAY_VOLUME_MOUNT_PATH when a volume is attached
DB_PATH = os.path.join(os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "."), "bot.db")

db = sqlite3.connect(DB_PATH)
db.execute("CREATE TABLE IF NOT EXISTS users "
           "(chat_id INTEGER PRIMARY KEY, position INTEGER DEFAULT 0, active INTEGER DEFAULT 0)")
db.commit()


def position(chat_id):
    db.execute("INSERT OR IGNORE INTO users (chat_id) VALUES (?)", (chat_id,))
    db.commit()
    return db.execute("SELECT position FROM users WHERE chat_id=?", (chat_id,)).fetchone()[0]


def set_active(chat_id, value):
    position(chat_id)
    db.execute("UPDATE users SET active=? WHERE chat_id=?", (value, chat_id))
    db.commit()


async def send_next_word(bot, chat_id):
    pos = position(chat_id)
    word, kind, meaning, example = WORDS[pos % len(WORDS)]
    await bot.send_message(
        chat_id,
        f"📘 <b>{word}</b> <i>({kind})</i>\n\n<b>Meaning:</b> {meaning}\n<b>Example:</b> {example}",
        parse_mode=ParseMode.HTML,
    )
    db.execute("UPDATE users SET position=? WHERE chat_id=?", (pos + 1, chat_id))
    db.commit()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    set_active(update.effective_chat.id, 1)
    await update.message.reply_text(
        f"Welcome! You'll get a new English word every day at {HOUR:02d}:00 ({TZ.key}).\n\n"
        "/word - learn another word now\n/quiz - test yourself\n/stop - pause daily words"
    )
    await send_next_word(context.bot, update.effective_chat.id)


async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    set_active(update.effective_chat.id, 0)
    await update.message.reply_text("Daily words paused. Send /start to resume.")


async def word(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_next_word(context.bot, update.effective_chat.id)


async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    learned = min(position(update.effective_chat.id), len(WORDS))
    if learned == 0:
        await update.message.reply_text("Learn a word first with /word.")
        return
    answer = random.randrange(learned)
    options = random.sample([i for i in range(len(WORDS)) if i != answer], 3) + [answer]
    random.shuffle(options)
    buttons = [[InlineKeyboardButton(WORDS[i][0], callback_data=f"{i}:{answer}")] for i in options]
    await update.message.reply_text(
        f"Which word means: {WORDS[answer][2]}?", reply_markup=InlineKeyboardMarkup(buttons)
    )


async def check_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chosen, answer = map(int, query.data.split(":"))
    result = "✅ Correct!" if chosen == answer else "❌ Not quite."
    await query.edit_message_text(
        f"{result}\n\n{WORDS[answer][0]}: {WORDS[answer][2]}\n\nTry another with /quiz"
    )


async def daily_job(context: ContextTypes.DEFAULT_TYPE):
    for (chat_id,) in db.execute("SELECT chat_id FROM users WHERE active=1").fetchall():
        try:
            await send_next_word(context.bot, chat_id)
        except Forbidden:  # user blocked the bot
            set_active(chat_id, 0)
        except TelegramError:
            logging.exception("Could not send to %s", chat_id)


def main():
    app = Application.builder().token(TOKEN).build()
    for name, handler in [("start", start), ("stop", stop), ("word", word), ("quiz", quiz)]:
        app.add_handler(CommandHandler(name, handler))
    app.add_handler(CallbackQueryHandler(check_answer))
    app.job_queue.run_daily(daily_job, time=dt.time(hour=HOUR, tzinfo=TZ))
    app.run_polling()


if __name__ == "__main__":
    main()

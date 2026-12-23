
import os
import sqlite3
import logging
from datetime import datetime

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ==============================
# TRIBEX WORLD STRATEGY BOT
# ==============================

BOT_TOKEN = os.getenv("8998911385:AAGsBY6XFtUbN9ZzoHxZDWgfpbPJOK8a61E")
CHANNEL_ID = os.getenv("CHANNEL_ID")

DB_NAME = "tribex.db"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)


# ==============================
# DATABASE
# ==============================

def database():
    return sqlite3.connect(DB_NAME)


def initialize_database():
    with database() as db:
        db.execute("""
        CREATE TABLE IF NOT EXISTS countries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER UNIQUE,
            name TEXT UNIQUE,
            tag TEXT UNIQUE,
            flag TEXT,
            money INTEGER DEFAULT 10000,
            food INTEGER DEFAULT 1000,
            industry INTEGER DEFAULT 1,
            population INTEGER DEFAULT 1000000,
            created_at TEXT
        )
        """)

        db.execute("""
        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country_id INTEGER,
            content TEXT,
            created_at TEXT
        )
        """)


def get_country(user_id):
    with database() as db:
        db.row_factory = sqlite3.Row
        return db.execute(
            "SELECT * FROM countries WHERE owner_id=?",
            (user_id,)
        ).fetchone()


# ==============================
# MAIN MENU
# ==============================

def main_keyboard():
    return ReplyKeyboardMarkup(
        [
            ["🏳️ کشور من", "➕ ساخت کشور"],
            ["💰 اقتصاد", "🏭 صنعت"],
            ["🛡️ ارتش", "🔬 پژوهشگاه"],
            ["🤝 دیپلماسی", "🌐 بازار جهانی"],
            ["🏆 جام جهانی", "📢 بیانیه"],
            ["🏆 رتبه‌بندی", "📰 اخبار جهان"],
        ],
        resize_keyboard=True
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🌍 به دنیای TRIBEX خوش آمدی!\n\n"
        "کشور خودت را بساز و وارد دنیای شبیه‌سازی شو.\n\n"
        "برای شروع از دستور /country استفاده کن.",
        reply_markup=main_keyboard()
    )


# ==============================
# CREATE COUNTRY
# ==============================

async def country_help(update, context):
    await update.message.reply_text(
        "برای ساخت کشور این قالب را بفرست:\n\n"
        "/newcountry نام کشور | تگ | پرچم\n\n"
        "مثال:\n"
        "/newcountry ایران | Iran | 🇮🇷"
    )


async def new_country(update, context):
    user_id = update.effective_user.id

    if get_country(user_id):
        await update.message.reply_text(
            "⚠️ تو قبلاً یک کشور ساخته‌ای."
        )
        return

    raw = update.message.text.replace("/newcountry", "", 1).strip()
    parts = [x.strip() for x in raw.split("|")]

    if len(parts) != 3:
        await country_help(update, context)
        return

    name, tag, flag = parts

    if not name or not tag or not flag:
        await update.message.reply_text("اطلاعات کشور ناقص است.")
        return

    if len(name) > 40 or len(tag) > 20:
        await update.message.reply_text("نام یا تگ بیش از حد طولانی است.")
        return

    try:
        with database() as db:
            db.execute("""
            INSERT INTO countries
            (owner_id, name, tag, flag, created_at)
            VALUES (?, ?, ?, ?, ?)
            """, (
                user_id,
                name,
                tag.lstrip("#"),
                flag,
                datetime.now().isoformat()
            ))

        await update.message.reply_text(
            f"🎉 کشور تو ساخته شد!\n\n"
            f"{flag} {name}\n"
            f"🏷 #{tag.lstrip('#')}\n"
            f"💰 خزانه: 10,000\n"
            f"🌾 غذا: 1,000",
            reply_markup=main_keyboard()
        )

    except sqlite3.IntegrityError:
        await update.message.reply_text(
            "این نام یا تگ قبلاً استفاده شده است."
        )


# ==============================
# COUNTRY INFORMATION
# ==============================

async def country_info(update, context):
    country = get_country(update.effective_user.id)

    if not country:
        await update.message.reply_text(
            "ابتدا کشور خودت را بساز: /country"
        )
        return

    await update.message.reply_text(
        f"🏳️ کشور: {country['flag']} {country['name']}\n"
        f"🏷 تگ: #{country['tag']}\n\n"
        f"💰 خزانه: {country['money']:,}\n"
        f"🌾 غذا: {country['food']:,}\n"
        f"🏭 سطح صنعت: {country['industry']}\n"
        f"👥 جمعیت: {country['population']:,}"
    )


# ==============================
# ECONOMY
# ==============================

async def economy(update, context):
    country = get_country(update.effective_user.id)

    if not country:
        await update.message.reply_text("ابتدا کشور بساز.")
        return

    await update.message.reply_text(
        "💰 اقتصاد کشور\n\n"
        f"خزانه: {country['money']:,}\n"
        f"غذا: {country['food']:,}\n"
        f"سطح صنعت: {country['industry']}\n\n"
        "سامانه اقتصاد در نسخه بعدی توسعه پیدا می‌کند."
    )


# ==============================
# ANNOUNCEMENTS
# ==============================

def announcement_template(country, content):
    return (
        "╔════════════════════════╗\n"
        "       📢 بیانیه رسمی\n"
        "╠════════════════════════╣\n"
        f"{country['flag']} کشور: {country['name']}\n"
        f"🏷 شناسه: #{country['tag']}\n"
        f"📅 تاریخ: {datetime.now():%Y-%m-%d}\n"
        "╠════════════════════════╣\n"
        f"{content}\n"
        "╚════════════════════════╝"
    )


async def announce_help(update, context):
    await update.message.reply_text(
        "برای انتشار بیانیه بنویس:\n\n"
        "/announce متن بیانیه"
    )


async def announce(update, context):
    country = get_country(update.effective_user.id)

    if not country:
        await update.message.reply_text("ابتدا کشور بساز.")
        return

    if not CHANNEL_ID:
        await update.message.reply_text(
            "آیدی کانال هنوز در تنظیمات هاست قرار نگرفته است."
        )
        return

    content = update.message.text.replace(
        "/announce", "", 1
    ).strip()

    if not content or len(content) > 3000:
        await update.message.reply_text(
            "متن بیانیه باید بین ۱ تا ۳۰۰۰ کاراکتر باشد."
        )
        return

    message = announcement_template(country, content)

    try:
        sent = await context.bot.send_message(
            chat_id=CHANNEL_ID,
            text=message
        )

        with database() as db:
            db.execute("""
            INSERT INTO announcements
            (country_id, content, created_at)
            VALUES (?, ?, ?)
            """, (
                country["id"],
                content,
                datetime.now().isoformat()
            ))

        await update.message.reply_text(
            "✅ بیانیه با موفقیت منتشر شد."
        )

    except Exception:
        logger.exception("Announcement publishing failed")
        await update.message.reply_text(
            "❌ انتشار ناموفق بود. دسترسی ربات به کانال را بررسی کن."
        )


# ==============================
# BUTTONS
# ==============================

async def buttons(update, context):
    text = update.message.text

    if text == "🏳️ کشور من":
        await country_info(update, context)

    elif text == "➕ ساخت کشور":
        await country_help(update, context)

    elif text == "💰 اقتصاد":
        await economy(update, context)

    elif text == "📢 بیانیه":
        await announce_help(update, context)

    else:
        await update.message.reply_text(
            "این بخش در نسخه بعدی فعال می‌شود."
        )


# ==============================
# ERROR HANDLER
# ==============================

async def error_handler(update, context):
    logger.exception("Bot error:", exc_info=context.error)


# ==============================
# START BOT
# ==============================

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN تنظیم نشده است.")

    initialize_database()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("country", country_help))
    app.add_handler(CommandHandler("newcountry", new_country))
    app.add_handler(CommandHandler("announce", announce))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            buttons
        )
    )

    app.add_error_handler(error_handler)

    logger.info("TRIBEX is starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
    

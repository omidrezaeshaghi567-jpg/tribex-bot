import os
import sqlite3
import logging
from datetime import datetime, timezone

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

# ============================================================
# WWW - World simulation Telegram bot
# Configuration: set BOT_TOKEN, ADMIN_ID and CHANNEL_ID in
# your hosting provider's Environment variables.
# ============================================================

BOT_TOKEN = os.getenv("8998911385:AAGsBY6XFtUbN9ZzoHxZDWgfpbPJOK8a61E", "").strip()
ADMIN_ID = int(os.getenv("8831703563", "0") or 0)
CHANNEL_ID = os.getenv("-1005914743237", "").strip()
DB_PATH = os.getenv("DATABASE_PATH", "www.sqlite3")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
log = logging.getLogger("WWW")


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with connect() as db:
        db.execute("""
        CREATE TABLE IF NOT EXISTS countries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER UNIQUE NOT NULL,
            name TEXT NOT NULL UNIQUE,
            tag TEXT NOT NULL UNIQUE,
            ancient_name TEXT NOT NULL,
            leader TEXT NOT NULL,
            region TEXT NOT NULL,
            flag TEXT NOT NULL DEFAULT '🏳️',
            treasury INTEGER NOT NULL DEFAULT 100000,
            gdp INTEGER NOT NULL DEFAULT 1000000,
            population INTEGER NOT NULL DEFAULT 1000000,
            resources INTEGER NOT NULL DEFAULT 50,
            industry INTEGER NOT NULL DEFAULT 1,
            agriculture INTEGER NOT NULL DEFAULT 1,
            infrastructure INTEGER NOT NULL DEFAULT 1,
            stadium INTEGER NOT NULL DEFAULT 1,
            defense_budget INTEGER NOT NULL DEFAULT 10000,
            readiness INTEGER NOT NULL DEFAULT 50,
            inflation REAL NOT NULL DEFAULT 2.0,
            debt INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS pending (
            user_id INTEGER PRIMARY KEY,
            step TEXT NOT NULL,
            payload TEXT NOT NULL DEFAULT ''
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS treaties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country_a INTEGER NOT NULL,
            country_b INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            UNIQUE(country_a, country_b)
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country_id INTEGER NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS clans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            tag TEXT NOT NULL UNIQUE,
            leader_id INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS clan_members (
            clan_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL UNIQUE,
            role TEXT NOT NULL DEFAULT 'member',
            PRIMARY KEY(clan_id, user_id)
        )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_country(user_id):
    with connect() as db:
        return db.execute(
            "SELECT * FROM countries WHERE owner_id=?", (user_id,)
        ).fetchone()


def get_country_by_id(country_id):
    with connect() as db:
        return db.execute(
            "SELECT * FROM countries WHERE id=?", (country_id,)
        ).fetchone()


def main_menu():
    rows = [
        [("🏳️ کشور من", "country"), ("➕ ساخت کشور", "create")],
        [("💰 اقتصاد", "economy"), ("⛏️ منابع", "resources")],
        [("🏭 صنعت و کشاورزی", "industry"), ("🏗️ زیرساخت", "infra")],
        [("🛡️ دفاع و آمادگی", "defense"), ("🏟️ ورزشگاه", "stadium")],
        [("🤝 دیپلماسی", "diplomacy"), ("👥 کلن‌ها", "clans")],
        [("📰 اخبار جهان", "news"), ("📢 بیانیه", "announce")],
        [("🏆 رتبه‌بندی", "ranking"), ("⚙️ راهنما", "help")],
    ]
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(label, callback_data=data) for label, data in row]
        for row in rows
    ])


def back_menu():
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("⬅️ منوی اصلی", callback_data="menu")]]
    )


def country_text(c):
    return (
        f"{c['flag']} <b>{c['name']}</b>  |  <code>#{c['tag']}</code>\n"
        f"نام باستانی: {c['ancient_name']}\n"
        f"رهبر: {c['leader']}\n"
        f"منطقه مبنا: {c['region']}\n\n"
        f"💰 خزانه: {c['treasury']:,}\n"
        f"📊 تولید ناخالص داخلی بازی: {c['gdp']:,}\n"
        f"👥 جمعیت مبنا: {c['population']:,}\n"
        f"⛏️ شاخص منابع: {c['resources']}/100\n"
        f"🏭 صنعت: سطح {c['industry']}\n"
        f"🌾 کشاورزی: سطح {c['agriculture']}\n"
        f"🏗️ زیرساخت: سطح {c['infrastructure']}\n"
        f"🏟️ ورزشگاه: سطح {c['stadium']}\n"
        f"🛡️ بودجه دفاعی: {c['defense_budget']:,}\n"
        f"🟢 آمادگی دفاعی: {c['readiness']}%\n"
        f"📈 تورم شبیه‌سازی: {c['inflation']:.1f}%\n"
        f"📉 بدهی: {c['debt']:,}"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🌍 <b>به WWW خوش آمدی</b>\n"
        "شبیه‌ساز مدیریت کشورها و جهان.\n\n"
        "برای آغاز، کشور بساز یا از منوی زیر استفاده کن.",
        reply_markup=main_menu(), parse_mode="HTML"
    )


async def show_menu(query):
    await query.edit_message_text(
        "🌍 <b>WWW | منوی اصلی</b>\nیک بخش را انتخاب کن.",
        reply_markup=main_menu(), parse_mode="HTML"
    )


async def begin_creation(query, context):
    user_id = query.from_user.id
    if get_country(user_id):
        await query.edit_message_text(
            "شما قبلاً کشور ساخته‌اید. برای دیدن اطلاعات، «کشور من» را بزنید.",
            reply_markup=back_menu()
        )
        return
    with connect() as db:
        db.execute(
            "INSERT OR REPLACE INTO pending(user_id,step,payload) VALUES(?,?,?)",
            (user_id, "name", "")
        )
    await query.edit_message_text(
        "🏳️ <b>ساخت کشور | مرحله ۱ از ۵</b>\nنام کشور را در یک پیام بفرست.",
        parse_mode="HTML", reply_markup=back_menu()
    )


async def receive_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    value = (update.message.text or "").strip()
    if not value:
        return
    with connect() as db:
        p = db.execute(
            "SELECT * FROM pending WHERE user_id=?", (user_id,)
        ).fetchone()

    if not p:
        await update.message.reply_text(
            "از دکمه‌های منو استفاده کن.", reply_markup=main_menu()
        )
        return

    step = p["step"]
    payload = p["payload"]

    if len(value) > 60:
        await update.message.reply_text("متن خیلی طولانی است؛ کوتاه‌تر بفرست.")
        return

    if step == "name":
        with connect() as db:
            duplicate = db.execute(
                "SELECT 1 FROM countries WHERE lower(name)=lower(?)", (value,)
            ).fetchone()
            if duplicate:
                await update.message.reply_text("این نام قبلاً ثبت شده؛ نام دیگری بفرست.")
                return
            db.execute(
                "UPDATE pending SET step=?,payload=? WHERE user_id=?",
                ("ancient", value, user_id)
            )
        await update.message.reply_text("نام باستانی کشور را بفرست:")
    elif step == "ancient":
        with connect() as db:
            db.execute(
                "UPDATE pending SET step=?,payload=? WHERE user_id=?",
                ("leader", payload + "\n" + value, user_id)
            )
        await update.message.reply_text("نام رهبر کشور را بفرست:")
    elif step == "leader":
        with connect() as db:
            db.execute(
                "UPDATE pending SET step=?,payload=? WHERE user_id=?",
                ("region", payload + "\n" + value, user_id)
            )
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("اروپا", callback_data="region|اروپا"),
             InlineKeyboardButton("آسیا", callback_data="region|آسیا")],
            [InlineKeyboardButton("آفریقا", callback_data="region|آفریقا"),
             InlineKeyboardButton("آمریکای شمالی", callback_data="region|آمریکای شمالی")],
            [InlineKeyboardButton("آمریکای جنوبی", callback_data="region|آمریکای جنوبی"),
             InlineKeyboardButton("اقیانوسیه", callback_data="region|اقیانوسیه")],
            [InlineKeyboardButton("لغو", callback_data="menu")]
        ])
        await update.message.reply_text(
            "قلمرو/منطقه جغرافیایی مبنای کشور را انتخاب کن:",
            reply_markup=keyboard
        )
    else:
        await update.message.reply_text("از دکمه‌های نمایش‌داده‌شده استفاده کن.")


# این مقادیر صرفاً «پارامترهای آغازین بازی» هستند، نه آمار زنده یا رسمی.
# برای نسخه مبتنی بر داده واقعی باید مجموعه‌داده معتبر، سال مرجع و منبع به آن افزوده شود.
REGION_PROFILES = {
    "اروپا": (750000, 8500000, 65, 3.0, 18000),
    "آسیا": (500000, 7000000, 75, 4.0, 15000),
    "آفریقا": (180000, 2500000, 70, 5.0, 7000),
    "آمریکای شمالی": (900000, 10000000, 60, 2.5, 22000),
    "آمریکای جنوبی": (420000, 4500000, 80, 4.5, 11000),
    "اقیانوسیه": (600000, 5000000, 55, 3.0, 12000),
}


async def create_from_region(query, region):
    user_id = query.from_user.id
    with connect() as db:
        p = db.execute(
            "SELECT * FROM pending WHERE user_id=?", (user_id,)
        ).fetchone()
        if not p or p["step"] != "region":
            await query.edit_message_text("فرایند ساخت کشور فعال نیست.", reply_markup=back_menu())
            return
        parts = p["payload"].split("\n")
        if len(parts) != 3:
            await query.edit_message_text("اطلاعات ساخت کشور ناقص است. دوباره شروع کن.", reply_markup=back_menu())
            return
        name, ancient, leader = parts
        profile = REGION_PROFILES[region]
        treasury, gdp, resources, inflation, defense = profile
        base = "".join(ch for ch in name.upper() if ch.isalnum())[:3]
        tag = (base or "WWW")
        suffix = 1
        while db.execute("SELECT 1 FROM countries WHERE tag=?", (tag,)).fetchone():
            suffix += 1
            tag = f"{(base or 'WWW')[:2]}{suffix}"
        db.execute("""
            INSERT INTO countries
            (owner_id,name,tag,ancient_name,leader,region,flag,treasury,gdp,
             population,resources,industry,agriculture,infrastructure,stadium,
             defense_budget,readiness,inflation,debt,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            user_id, name, tag, ancient, leader, region, "🏳️",
            treasury, gdp, 1000000, resources, 1, 1, 1, 1,
            defense, 50, inflation, 0, now()
        ))
        country_id = db.execute(
            "SELECT id FROM countries WHERE owner_id=?", (user_id,)
        ).fetchone()["id"]
        db.execute("DELETE FROM pending WHERE user_id=?", (user_id,))
    c = get_country(user_id)
    await query.edit_message_text(
        "✅ <b>کشور با موفقیت تأسیس شد!</b>\n\n" + country_text(c),
        parse_mode="HTML", reply_markup=back_menu()
    )


async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "menu":
        await show_menu(q)
        return
    if data == "create":
        await begin_creation(q, context)
        return
    if data.startswith("region|"):
        await create_from_region(q, data.split("|", 1)[1])
        return

    c = get_country(q.from_user.id)
    if data == "help":
        await q.edit_message_text(
            "راهنما: ابتدا کشور بساز. سپس از بخش‌های اقتصاد، منابع، صنعت، زیرساخت، دفاع، دیپلماسی و کلن استفاده کن.",
            reply_markup=back_menu()
        )
        return
    if data == "country":
        if not c:
            await q.edit_message_text("هنوز کشوری نداری؛ ابتدا کشور بساز.", reply_markup=back_menu())
        else:
            await q.edit_message_text(country_text(c), parse_mode="HTML", reply_markup=back_menu())
        return
    if data == "ranking":
        with connect() as db:
            rows = db.execute(
                "SELECT name,tag,treasury,gdp FROM countries ORDER BY gdp DESC LIMIT 10"
            ).fetchall()
        text = "🏆 <b>رتبه‌بندی کشورها بر اساس GDP بازی</b>\n\n"
        text += "\n".join(
            f"{i}. {r['name']} (#{r['tag']}) — {r['gdp']:,}"
            for i, r in enumerate(rows, 1)
        ) if rows else "هنوز کشوری ثبت نشده است."
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=back_menu())
        return
    if data == "news":
        with connect() as db:
            rows = db.execute(
                "SELECT message,created_at FROM events ORDER BY id DESC LIMIT 8"
            ).fetchall()
        text = "📰 <b>اخبار جهان</b>\n\n" + (
            "\n".join(f"• {r['message']}" for r in rows) if rows
            else "هنوز رویدادی ثبت نشده است."
        )
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=back_menu())
        return
    if not c:
        await q.edit_message_text("ابتدا کشور خودت را بساز.", reply_markup=back_menu())
        return

    if data == "economy":
        text = (
            "💰 <b>اقتصاد</b>\n\n"
            f"خزانه: {c['treasury']:,}\nGDP بازی: {c['gdp']:,}\n"
            f"تورم: {c['inflation']:.1f}%\nبدهی: {c['debt']:,}\n\n"
            "عملیات مالیاتی و بودجه‌ای در این نسخه به‌صورت مدیریتی و ساده پیاده شده‌اند."
        )
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ افزایش مالیات", callback_data="tax"),
             InlineKeyboardButton("💳 وام اضطراری", callback_data="loan")],
            [InlineKeyboardButton("🔄 بودجه دوره‌ای", callback_data="tick")],
            [InlineKeyboardButton("⬅️ بازگشت", callback_data="menu")]
        ])
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard)
        return

    if data == "tax":
        with connect() as db:
            db.execute(
                "UPDATE countries SET treasury=treasury+5000,inflation=MIN(50,inflation+0.3) WHERE owner_id=?",
                (q.from_user.id,)
            )
        await q.edit_message_text("مالیات در شبیه‌سازی افزایش یافت. خزانه بیشتر و فشار تورمی کمی بالاتر شد.", reply_markup=back_menu())
        return
    if data == "loan":
        with connect() as db:
            db.execute(
                "UPDATE countries SET treasury=treasury+20000,debt=debt+20000 WHERE owner_id=?",
                (q.from_user.id,)
            )
        await q.edit_message_text("وام شبیه‌سازی‌شده ثبت شد؛ خزانه و بدهی هر دو افزایش یافتند.", reply_markup=back_menu())
        return
    if data == "tick":
        with connect() as db:
            db.execute("""
                UPDATE countries
                SET treasury=MAX(0,treasury + CAST(gdp*0.01 AS INTEGER) - 3000),
                    inflation=MAX(0,inflation-0.1)
                WHERE owner_id=?
            """, (q.from_user.id,))
        await q.edit_message_text("یک دوره اقتصادی محاسبه شد.", reply_markup=back_menu())
        return
    if data == "resources":
        await q.edit_message_text(
            f"⛏️ منابع کشور\nشاخص منابع منطقه: {c['resources']}/100\n"
            "این شاخص یک پارامتر بازی است و ادعای اندازه‌گیری ذخایر واقعی منطقه را ندارد.",
            reply_markup=back_menu()
        )
        return
    if data == "industry":
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🏭 ارتقای صنعت", callback_data="upgrade|industry"),
             InlineKeyboardButton("🌾 ارتقای کشاورزی", callback_data="upgrade|agriculture")],
            [InlineKeyboardButton("⬅️ بازگشت", callback_data="menu")]
        ])
        await q.edit_message_text(
            f"🏭 صنعت: سطح {c['industry']}\n🌾 کشاورزی: سطح {c['agriculture']}\n"
            "هر ارتقا ۱۵٬۰۰۰ از خزانه هزینه دارد.",
            reply_markup=keyboard
        )
        return
    if data == "infra":
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🏗️ ارتقای زیرساخت", callback_data="upgrade|infrastructure")],
            [InlineKeyboardButton("⬅️ بازگشت", callback_data="menu")]
        ])
        await q.edit_message_text(
            f"سطح زیرساخت: {c['infrastructure']}\nهزینه ارتقا: ۲۰٬۰۰۰",
            reply_markup=keyboard
        )
        return
    if data == "stadium":
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🏟️ ارتقای ورزشگاه", callback_data="upgrade|stadium")],
            [InlineKeyboardButton("⬅️ بازگشت", callback_data="menu")]
        ])
        await q.edit_message_text(
            f"سطح ورزشگاه: {c['stadium']}\nهزینه ارتقا: ۱۸٬۰۰۰",
            reply_markup=keyboard
        )
        return
    if data.startswith("upgrade|"):
        field = data.split("|", 1)[1]
        costs = {"industry": 15000, "agriculture": 15000, "infrastructure": 20000, "stadium": 18000}
        labels = {"industry": "صنعت", "agriculture": "کشاورزی", "infrastructure": "زیرساخت", "stadium": "ورزشگاه"}
        cost = costs.get(field)
        if not cost:
            await q.edit_message_text("درخواست نامعتبر است.", reply_markup=back_menu())
            return
        with connect() as db:
            current = db.execute("SELECT treasury FROM countries WHERE owner_id=?", (q.from_user.id,)).fetchone()
            if current["treasury"] < cost:
                await q.edit_message_text("خزانه برای این ارتقا کافی نیست.", reply_markup=back_menu())
                return
            db.execute(
                f"UPDATE countries SET treasury=treasury-?, {field}={field}+1 WHERE owner_id=?",
                (cost, q.from_user.id)
            )
        await q.edit_message_text(f"ارتقای {labels[field]} انجام شد.", reply_markup=back_menu())
        return
    if data == "defense":
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("💰 افزایش بودجه دفاعی", callback_data="defense_budget"),
             InlineKeyboardButton("🟢 بهبود آمادگی", callback_data="readiness")],
            [InlineKeyboardButton("⬅️ بازگشت", callback_data="menu")]
        ])
        await q.edit_message_text(
            f"🛡️ بودجه دفاعی: {c['defense_budget']:,}\n"
            f"آمادگی: {c['readiness']}%\n"
            "این بخش در سطح مدیریت کلان و شاخص‌های انتزاعی کشور شبیه‌سازی می‌شود.",
            reply_markup=keyboard
        )
        return
    if data == "defense_budget":
        with connect() as db:
            row = db.execute("SELECT treasury FROM countries WHERE owner_id=?", (q.from_user.id,)).fetchone()
            if row["treasury"] < 10000:
                await q.edit_message_text("خزانه کافی نیست.", reply_markup=back_menu())
                return
            db.execute(
                "UPDATE countries SET treasury=treasury-10000,defense_budget=defense_budget+10000 WHERE owner_id=?",
                (q.from_user.id,)
            )
        await q.edit_message_text("بودجه دفاعی افزایش یافت.", reply_markup=back_menu())
        return
    if data == "readiness":
        with connect() as db:
            row = db.execute("SELECT treasury,readiness FROM countries WHERE owner_id=?", (q.from_user.id,)).fetchone()
            if row["treasury"] < 5000:
                await q.edit_message_text("خزانه کافی نیست.", reply_markup=back_menu())
                return
            db.execute(
                "UPDATE countries SET treasury=treasury-5000,readiness=MIN(100,readiness+5) WHERE owner_id=?",
                (q.from_user.id,)
            )
        await q.edit_message_text("شاخص آمادگی ۵ واحد افزایش یافت (حداکثر ۱۰۰).", reply_markup=back_menu())
        return
    if data == "diplomacy":
        with connect() as db:
            others = db.execute(
                "SELECT id,name,tag FROM countries WHERE owner_id<>? ORDER BY name LIMIT 15",
                (q.from_user.id,)
            ).fetchall()
        buttons = [
            [InlineKeyboardButton(f"🤝 درخواست پیمان با {r['name']}", callback_data=f"treaty|{r['id']}")]
            for r in others
        ]
        buttons.append([InlineKeyboardButton("⬅️ بازگشت", callback_data="menu")])
        await q.edit_message_text(
            "🤝 دیپلماسی\nبرای ثبت درخواست پیمان همکاری، کشور مقصد را انتخاب کن.",
            reply_markup=InlineKeyboardMarkup(buttons)
        )
        return
    if data.startswith("treaty|"):
        target_id = int(data.split("|", 1)[1])
        if target_id == c["id"]:
            await q.edit_message_text("نمی‌توانی با کشور خودت پیمان ببندی.", reply_markup=back_menu())
            return
        with connect() as db:
            a, b = sorted((c["id"], target_id))
            try:
                db.execute(
                    "INSERT INTO treaties(country_a,country_b,status,created_at) VALUES(?,?,?,?)",
                    (a, b, "pending", now())
                )
                await q.edit_message_text("درخواست پیمان ثبت شد. پذیرش دوطرفه در نسخه بعدی مدیریت می‌شود.", reply_markup=back_menu())
            except sqlite3.IntegrityError:
                await q.edit_message_text("برای این دو کشور درخواست پیمان قبلاً ثبت شده است.", reply_markup=back_menu())
        return
    if data == "clans":
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ ساخت کلن", callback_data="clan_create")],
            [InlineKeyboardButton("📋 فهرست کلن‌ها", callback_data="clan_list")],
            [InlineKeyboardButton("⬅️ بازگشت", callback_data="menu")]
        ])
        await q.edit_message_text("👥 بخش کلن‌ها", reply_markup=keyboard)
        return
    if data == "clan_create":
        context.user_data["awaiting_clan"] = True
        await q.edit_message_text("نام کلن و تگ را با این قالب بفرست:\nنام کلن | TAG", reply_markup=back_menu())
        return
    if data == "clan_list":
        with connect() as db:
            rows = db.execute("SELECT name,tag FROM clans ORDER BY id DESC LIMIT 15").fetchall()
        text = "👥 کلن‌ها\n\n" + ("\n".join(f"• {r['name']} | #{r['tag']}" for r in rows) if rows else "هنوز کلنی ساخته نشده است.")
        await q.edit_message_text(text, reply_markup=back_menu())
        return
    if data == "announce":
        context.user_data["awaiting_announcement"] = True
        await q.edit_message_text("متن بیانیه را در یک پیام بفرست. (حداکثر ۳۰۰۰ نویسه)", reply_markup=back_menu())
        return
    await q.edit_message_text("این گزینه شناخته نشد.", reply_markup=back_menu())


async def handle_pending_actions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    value = (update.message.text or "").strip()

    if context.user_data.get("awaiting_announcement"):
        context.user_data["awaiting_announcement"] = False
        c = get_country(user_id)
        if not c:
            await update.message.reply_text("ابتدا کشور بساز.", reply_markup=main_menu())
            return
        if not value or len(value) > 3000:
            await update.message.reply_text("متن بیانیه باید بین ۱ تا ۳۰۰۰ نویسه باشد.")
            return
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        post = (
            "╔══════════════════════════╗\n"
            "          📢 بیانیه رسمی\n"
            "╠══════════════════════════╣\n"
            f"{c['flag']} {c['name']}  |  #{c['tag']}\n"
            f"رهبر: {c['leader']}\n"
            f"تاریخ: {stamp}\n"
            "╠══════════════════════════╣\n"
            f"{value}\n"
            "╚══════════════════════════╝"
        )
        with connect() as db:
            db.execute(
                "INSERT INTO announcements(country_id,body,created_at) VALUES(?,?,?)",
                (c["id"], value, now())
            )
        if CHANNEL_ID:
            try:
                await context.bot.send_message(chat_id=CHANNEL_ID, text=post)
                await update.message.reply_text("بیانیه در کانال منتشر شد.", reply_markup=main_menu())
            except Exception:
                log.exception("Channel publish failed")
                await update.message.reply_text("بیانیه ذخیره شد اما ارسال به کانال ناموفق بود. دسترسی ربات و CHANNEL_ID را بررسی کن.", reply_markup=main_menu())
        else:
            await update.message.reply_text("بیانیه ذخیره شد. CHANNEL_ID تنظیم نشده است.", reply_markup=main_menu())
        return

    if context.user_data.get("awaiting_clan"):
        context.user_data["awaiting_clan"] = False
        parts = [x.strip() for x in value.split("|")]
        if len(parts) != 2 or not all(parts):
            await update.message.reply_text("قالب درست: نام کلن | TAG", reply_markup=main_menu())
            return
        name, tag = parts
        try:
            with connect() as db:
                cur = db.execute(
                    "INSERT INTO clans(name,tag,leader_id,created_at) VALUES(?,?,?,?)",
                    (name[:50], tag.lstrip("#")[:12], user_id, now())
                )
                db.execute(
                    "INSERT INTO clan_members(clan_id,user_id,role) VALUES(?,?,?)",
                    (cur.lastrowid, user_id, "leader")
                )
            await update.message.reply_text("کلن ساخته شد و شما رهبر آن هستید.", reply_markup=main_menu())
        except sqlite3.IntegrityError:
            await update.message.reply_text("نام یا تگ کلن قبلاً استفاده شده است.", reply_markup=main_menu())
        return

    await receive_text(update, context)


async def admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not ADMIN_ID or update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("اجازه دسترسی نداری.")
        return
    if not context.args:
        await update.message.reply_text("استفاده: /broadcast متن پیام")
        return
    message = " ".join(context.args)
    with connect() as db:
        users = db.execute("SELECT owner_id FROM countries").fetchall()
    sent = 0
    for row in users:
        try:
            await context.bot.send_message(row["owner_id"], message)
            sent += 1
        except Exception:
            log.warning("Could not message user %s", row["owner_id"])
    await update.message.reply_text(f"پیام برای {sent} صاحب کشور ارسال شد.")


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not ADMIN_ID or update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("اجازه دسترسی نداری.")
        return
    with connect() as db:
        count = db.execute("SELECT COUNT(*) AS n FROM countries").fetchone()["n"]
    await update.message.reply_text(f"تعداد کشورهای ثبت‌شده: {count}")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.exception("Unhandled bot error", exc_info=context.error)


def main():
    if not BOT_TOKEN:
        raise RuntimeError("متغیر BOT_TOKEN در Environment تنظیم نشده است.")
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("broadcast", admin_broadcast))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_pending_actions))
    app.add_error_handler(error_handler)
    log.info("WWW bot starting")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
    

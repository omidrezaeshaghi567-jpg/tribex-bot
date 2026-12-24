# WWW — World & State Simulator
# Python 3.11+ | python-telegram-bot 21.10
# All economy/military figures are game-simulation values, not live official statistics.
# Combat resolution is abstract and non-operational.

import os, re, json, math, time, sqlite3, logging, random
from datetime import datetime, timezone, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x) for x in re.split(r"[,;\s]+", os.getenv("ADMIN_IDS", os.getenv("ADMIN_ID", ""))) if x.lstrip("-").isdigit()}
DB_PATH = os.getenv("WWW_DB_PATH", os.getenv("DATABASE_PATH", "www_world.sqlite3"))
CHANNEL_ID = os.getenv("CHANNEL_ID", "").strip()
DEFAULT_DEFENCE_HOURS = int(os.getenv("DEFENCE_HOURS", "24"))
FACTORY_LIMIT = int(os.getenv("FACTORY_LIMIT", "6"))
FACTORY_COOLDOWN_HOURS = int(os.getenv("FACTORY_COOLDOWN_HOURS", "24"))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("WWW")

# Illustrative game-start baselines only. Update with dated official datasets before calling them real-world facts.
REGIONS = {
 "ایران":(89_000_000,400,82,58,55), "آلمان":(84_000_000,4500,35,88,92),
 "ترکیه":(86_000_000,1100,43,72,75), "فرانسه":(68_000_000,3100,42,78,91),
 "ژاپن":(124_000_000,4200,18,90,95), "عربستان":(36_000_000,1100,90,54,72),
 "برزیل":(216_000_000,2200,85,68,62), "آمریکا":(335_000_000,27000,88,92,94),
 "چین":(1_410_000_000,18000,78,96,90), "هند":(1_430_000_000,3900,72,70,65),
 "کانادا":(40_000_000,2200,92,75,88), "استرالیا":(27_000_000,1700,95,65,84),
 "مصر":(113_000_000,400,48,52,58), "پاکستان":(241_000_000,375,52,48,48),
 "آفریقای جنوبی":(63_000_000,400,86,62,60), "ایتالیا":(59_000_000,2300,35,80,88),
 "اسپانیا":(48_000_000,1600,40,75,86), "بریتانیا":(68_000_000,3300,30,82,90),
 "کره جنوبی":(52_000_000,1700,25,90,93), "اندونزی":(278_000_000,1400,70,60,58)
}
FLAGS=["🏳️","🚩","🌐","⭐","🔷","🟩","🟥","🟦","🟨","🟪"]
ASSETS = {
 "air_factory":("کارخانه صنایع هوایی",180,"air",2),
 "land_factory":("کارخانه تجهیزات زمینی",140,"land",3),
 "naval_factory":("کارخانه صنایع دریایی",220,"naval",1),
 "support_factory":("کارخانه تجهیزات پشتیبانی",100,"support",4)
}
ITEMS = {
 "air_unit":("واحد هوایی بازی",45,"air",1),
 "land_unit":("واحد زمینی بازی",30,"land",1),
 "naval_unit":("واحد دریایی بازی",65,"naval",1),
 "support_unit":("واحد پشتیبانی",18,"support",1)
}
INFRA = {
 "road":("راه و جاده",35,2), "rail":("راه‌آهن",90,4), "port":("بندر",110,4),
 "power":("زیرساخت برق",75,3), "internet":("شبکه ارتباطی",55,3),
 "hospital":("بیمارستان",65,3), "school":("مدرسه",50,3), "stadium":("ورزشگاه",80,2)
}

def conn():
    c=sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init_db():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS countries(
          id INTEGER PRIMARY KEY, owner INTEGER UNIQUE NOT NULL, name TEXT UNIQUE COLLATE NOCASE NOT NULL,
          tag TEXT UNIQUE NOT NULL, ancient TEXT, leader TEXT, region TEXT, flag TEXT,
          population INTEGER, gdp REAL, treasury REAL, income REAL DEFAULT 0, expenses REAL DEFAULT 0,
          debt REAL DEFAULT 0, inflation REAL DEFAULT 4, resources INTEGER DEFAULT 50,
          industry INTEGER DEFAULT 50, infrastructure INTEGER DEFAULT 50, readiness INTEGER DEFAULT 50,
          happiness INTEGER DEFAULT 60, day INTEGER DEFAULT 1, created REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS inventory(
          id INTEGER PRIMARY KEY, country_id INTEGER NOT NULL REFERENCES countries(id) ON DELETE CASCADE,
          item TEXT NOT NULL, qty INTEGER NOT NULL DEFAULT 0, reserved INTEGER NOT NULL DEFAULT 0,
          UNIQUE(country_id,item)
        );
        CREATE TABLE IF NOT EXISTS factories(
          id INTEGER PRIMARY KEY, country_id INTEGER NOT NULL REFERENCES countries(id) ON DELETE CASCADE,
          kind TEXT NOT NULL, level INTEGER DEFAULT 1, last_built REAL NOT NULL, last_produced REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS projects(
          id INTEGER PRIMARY KEY, country_id INTEGER, kind TEXT, level INTEGER DEFAULT 0,
          UNIQUE(country_id,kind)
        );
        CREATE TABLE IF NOT EXISTS diplomacy(
          id INTEGER PRIMARY KEY, from_country INTEGER, to_country INTEGER, kind TEXT, status TEXT DEFAULT 'pending',
          created REAL, UNIQUE(from_country,to_country,kind)
        );
        CREATE TABLE IF NOT EXISTS clubs(
          id INTEGER PRIMARY KEY, name TEXT UNIQUE, leader_country INTEGER, created REAL
        );
        CREATE TABLE IF NOT EXISTS club_members(
          club_id INTEGER, country_id INTEGER UNIQUE, role TEXT DEFAULT 'member',
          PRIMARY KEY(club_id,country_id)
        );
        CREATE TABLE IF NOT EXISTS announcements(
          id INTEGER PRIMARY KEY, country_id INTEGER, body TEXT, status TEXT DEFAULT 'pending',
          created REAL, reviewed_by INTEGER
        );
        CREATE TABLE IF NOT EXISTS wars(
          id INTEGER PRIMARY KEY, attacker INTEGER, defender INTEGER, scenario TEXT, budget REAL DEFAULT 0,
          status TEXT DEFAULT 'pending_admin', deadline REAL, result TEXT, created REAL,
          approved_by INTEGER
        );
        CREATE TABLE IF NOT EXISTS war_assets(
          id INTEGER PRIMARY KEY, war_id INTEGER, country_id INTEGER, item TEXT, qty INTEGER,
          side TEXT, FOREIGN KEY(war_id) REFERENCES wars(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS loans(
          id INTEGER PRIMARY KEY, lender INTEGER, borrower INTEGER, principal REAL, remaining REAL,
          rate REAL, installment REAL, due REAL, status TEXT DEFAULT 'active'
        );
        CREATE TABLE IF NOT EXISTS market(
          id INTEGER PRIMARY KEY, seller INTEGER, item TEXT, qty INTEGER, price REAL, status TEXT DEFAULT 'open', created REAL
        );
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE IF NOT EXISTS audit(
          id INTEGER PRIMARY KEY, actor INTEGER, action TEXT, detail TEXT, created REAL
        );
        CREATE TABLE IF NOT EXISTS wc(
          id INTEGER PRIMARY KEY, year INTEGER, status TEXT DEFAULT 'registration', champion INTEGER
        );
        CREATE TABLE IF NOT EXISTS wc_teams(tournament INTEGER,country_id INTEGER,points INTEGER DEFAULT 0,
          gf INTEGER DEFAULT 0,ga INTEGER DEFAULT 0,played INTEGER DEFAULT 0,PRIMARY KEY(tournament,country_id));
        CREATE TABLE IF NOT EXISTS wc_matches(
          id INTEGER PRIMARY KEY,tournament INTEGER,stage TEXT,home INTEGER,away INTEGER,gh INTEGER,ga INTEGER,status TEXT DEFAULT 'scheduled'
        );
        """)
        defaults={"defence_hours":str(DEFAULT_DEFENCE_HOURS),"factory_limit":str(FACTORY_LIMIT),
                  "factory_cooldown":str(FACTORY_COOLDOWN_HOURS),"channel_id":CHANNEL_ID}
        for k,v in defaults.items(): c.execute("INSERT OR IGNORE INTO settings VALUES(?,?)",(k,v))

def setting(k, default=""):
    with conn() as c:
        r=c.execute("SELECT value FROM settings WHERE key=?",(k,)).fetchone()
        return r["value"] if r else default

def audit(actor, action, detail=""):
    with conn() as c: c.execute("INSERT INTO audit(actor,action,detail,created) VALUES(?,?,?,?)",(actor,action,detail,time.time()))

def country(uid):
    with conn() as c: return c.execute("SELECT * FROM countries WHERE owner=?",(uid,)).fetchone()

def country_id(cid):
    with conn() as c: return c.execute("SELECT * FROM countries WHERE id=?",(cid,)).fetchone()

def money(x): return f"{x:,.1f} میلیون"

def make_tag(name, db):
    """Return a unique 4-character country tag, including for non-Latin names."""
    base=re.sub(r"[^A-Z0-9]", "", name.upper())[:3]
    for _ in range(100):
        tag=(base[:2] if base else "WW") + random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") + random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        tag=tag[:4]
        if not db.execute("SELECT 1 FROM countries WHERE tag=?",(tag,)).fetchone():
            return tag
    raise RuntimeError("Could not allocate a unique country tag")

def kb(rows):
    return InlineKeyboardMarkup([[InlineKeyboardButton(t,callback_data=d) for t,d in row] for row in rows])

def menu():
    return kb([[("🏳️ کشور من","country"),("💰 اقتصاد","economy")],
      [("🏗 زیرساخت","infra"),("🏭 صنعت و تولید","industry")],
      [("📦 انبار و بازار","inventory"),("🛡 قدرت دفاعی","defence")],
      [("🤝 دیپلماسی","diplomacy"),("🌐 سازمان ملل","un")],
      [("⚔️ سناریوی رقابتی","war"),("🏆 جام جهانی","wc")],
      [("📢 بیانیه‌ها","statement"),("🏅 رتبه‌بندی","ranking")],
      [("👥 کلن‌ها","clubs"),("🗺 نقشه جهان","map")]])

def admin_kb():
    return kb([[("📥 صف بیانیه‌ها","adm_ann"),("⚔️ صف سناریوها","adm_war")],
      [("⚙️ تنظیمات","adm_settings"),("📊 آمار جهان","adm_stats")],
      [("📣 تنظیم کانال","adm_channel"),("🔙 منو","home")]])

async def say(update, text, markup=None):
    if update.callback_query: await update.callback_query.message.reply_text(text,reply_markup=markup)
    else: await update.effective_message.reply_text(text,reply_markup=markup)

async def start(update:Update, context:ContextTypes.DEFAULT_TYPE):
    c=country(update.effective_user.id)
    if c: await say(update,f"🌍 به WWW خوش آمدی، {c['name']}!\nروز جهانی: {c['day']}",menu())
    else:
        await say(update,"🌍 به شبیه‌ساز WWW خوش آمدی.\nبرای تأسیس کشور، دکمه زیر را بزن.",kb([[("➕ تأسیس کشور","create")]]))

async def help_cmd(update,context):
    await say(update,"راهنما: تمام بخش‌ها از منوی دکمه‌ای قابل دسترسی‌اند.\n"
      "برای تکمیل ساخت کشور نام، نام باستانی، رهبر و منطقه را وارد کن.\n"
      "اعداد اقتصاد و قدرت، شاخص‌های شبیه‌سازی بازی‌اند؛ داده زنده رسمی نیستند.\n"
      "دستورها: /start /admin /advance (فقط ادمین)")

async def on_text(update:Update,context:ContextTypes.DEFAULT_TYPE):
    state=context.user_data.get("state")
    if not state: return
    value=update.message.text.strip()
    if state=="create_name":
        if len(value)<2 or len(value)>32: await update.message.reply_text("نام باید بین ۲ تا ۳۲ نویسه باشد."); return
        context.user_data["new_name"]=value; context.user_data["state"]="create_ancient"
        await update.message.reply_text("نام باستانی کشور را وارد کن:")
    elif state=="create_ancient":
        context.user_data["ancient"]=value[:40]; context.user_data["state"]="create_leader"
        await update.message.reply_text("نام رهبر کشور را وارد کن:")
    elif state=="create_leader":
        context.user_data["leader"]=value[:40]; context.user_data["state"]="create_region"
        await update.message.reply_text("منطقه پایه را انتخاب کن:",kb([[ (r,f"region:{r}") ] for r in REGIONS]))
    elif state=="statement":
        c=country(update.effective_user.id)
        if not c: context.user_data.clear(); return
        with conn() as db: db.execute("INSERT INTO announcements(country_id,body,created) VALUES(?,?,?)",(c["id"],value[:3000],time.time()))
        context.user_data.clear(); await update.message.reply_text("بیانیه ثبت شد و تا تأیید ادمین منتشر نمی‌شود.",reply_markup=menu())
    elif state=="war_scenario":
        context.user_data["scenario"]=value[:1000]; context.user_data["state"]="war_budget"
        await update.message.reply_text("بودجه بازی را به میلیون وارد کن (عدد):")
    elif state=="war_budget":
        try: budget=float(value.replace(",",""))
        except: await update.message.reply_text("فقط عدد وارد کن."); return
        c=country(update.effective_user.id)
        if not c or budget<0 or budget>c["treasury"]: await update.message.reply_text("بودجه نامعتبر یا بیشتر از خزانه است."); return
        context.user_data["war_budget"]=budget; context.user_data["state"]="war_defender"
        with conn() as db: rows=db.execute("SELECT id,name,tag FROM countries WHERE id<>?",(c["id"],)).fetchall()
        await update.message.reply_text("کشور مدافع را انتخاب کن:",kb([[(f"{r['name']} · {r['tag']}",f"war_def:{r['id']}")] for r in rows]))
    elif state=="loan_amount":
        try: amount=float(value)
        except: await update.message.reply_text("مبلغ را عددی وارد کن."); return
        c=country(update.effective_user.id)
        if not c or amount<=0 or amount>5000: await update.message.reply_text("مبلغ نامعتبر است؛ سقف درخواست ۵۰۰۰ میلیون است."); return
        with conn() as db:
            db.execute("INSERT INTO loans(lender,borrower,principal,remaining,rate,installment,due) VALUES(0,?,?,?,0.03,?,?)",
                       (c["id"],amount,amount,amount/12,time.time()+30*86400))
            db.execute("UPDATE countries SET treasury=treasury+? WHERE id=?",(amount,c["id"]))
            db.execute("UPDATE countries SET debt=debt+? WHERE id=?",(amount,c["id"]))
        audit(update.effective_user.id,"loan_request",str(amount))
        context.user_data.clear(); await update.message.reply_text("وام اضطراری بازی ثبت شد: بدهی و قسط ماهانه ایجاد شد.",reply_markup=menu())
    else:
        await update.message.reply_text("مرحله نامشخص بود؛ از /start دوباره وارد شو.")
        context.user_data.clear()

async def callback(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer()
    data=q.data; uid=q.from_user.id; c=country(uid)
    if data=="home": await q.message.reply_text("منوی اصلی WWW",reply_markup=menu()); return
    if data=="create":
        if c: await q.message.reply_text("هر کاربر فقط یک کشور دارد."); return
        context.user_data["state"]="create_name"; await q.message.reply_text("نام کشور را وارد کن:"); return
    if data.startswith("region:"):
        if not context.user_data.get("state")=="create_region": return
        region=data.split(":",1)[1]
        if region not in REGIONS: return
        name=context.user_data["new_name"]; pop,gdp,res,ind,infra=REGIONS[region]
        with conn() as db:
            if db.execute("SELECT 1 FROM countries WHERE name=? COLLATE NOCASE",(name,)).fetchone():
                await q.message.reply_text("نام کشور تکراری است؛ /start را بزن و نام دیگری انتخاب کن."); context.user_data.clear(); return
            tag=make_tag(name,db)
            cur=db.execute("""INSERT INTO countries(owner,name,tag,ancient,leader,region,flag,population,gdp,treasury,income,expenses,resources,industry,infrastructure,readiness,happiness,created)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (uid,name,tag,context.user_data["ancient"],context.user_data["leader"],region,random.choice(FLAGS),pop,gdp,gdp*.015,gdp*.002,gdp*.001,res,ind,infra,50,60,time.time()))
            cid=cur.lastrowid
            for item in ITEMS: db.execute("INSERT INTO inventory(country_id,item,qty) VALUES(?,?,?)",(cid,item,10 if item=="support_unit" else 3))
            db.execute("INSERT INTO audit(actor,action,detail,created) VALUES(?,?,?,?)",(uid,"country_created",name,time.time()))
        context.user_data.clear(); await q.message.reply_text(f"🎉 کشور تأسیس شد!\n{name} ({tag})\nمنطقه پایه: {region}\nجمعیت و اقتصاد از مقادیر آغازینِ شبیه‌سازی استفاده می‌کنند.",reply_markup=menu()); return
    if data.startswith("war_def:"):
        if not c: return
        defender=int(data.split(":")[1]); budget=context.user_data.get("war_budget",0); scenario=context.user_data.get("scenario","")
        if defender==c["id"] or not country_id(defender): return
        deadline=time.time()+int(setting("defence_hours","24"))*3600
        with conn() as db:
            db.execute("INSERT INTO wars(attacker,defender,scenario,budget,deadline,created) VALUES(?,?,?,?,?,?)",
                       (c["id"],defender,scenario,budget,deadline,time.time()))
        context.user_data.clear()
        dc=country_id(defender)
        try: await context.bot.send_message(dc["owner"],f"درخواست سناریوی رقابتی از {c['name']} ثبت شد؛ در صورت تأیید مدیریت، مهلت پاسخ شما آغاز می‌شود.")
        except: pass
        await q.message.reply_text("درخواست به صف ادمین رفت. تا تأیید ادمین هیچ اثر یا جریمه‌ای اعمال نمی‌شود.",reply_markup=menu()); return
    if data.startswith("assetadd:"):
        _,wid,item,qty=data.split(":"); wid=int(wid); qty=int(qty)
        with conn() as db:
            w=db.execute("SELECT * FROM wars WHERE id=? AND status='defender_response'",(wid,)).fetchone()
            if not w or not c or c["id"]!=w["defender"]: return
            inv=db.execute("SELECT qty,reserved FROM inventory WHERE country_id=? AND item=?",(c["id"],item)).fetchone()
            if not inv or qty>inv["qty"]-inv["reserved"]: await q.message.reply_text("موجودی آزاد کافی نیست."); return
            db.execute("INSERT INTO war_assets(war_id,country_id,item,qty,side) VALUES(?,?,?,?,?)",(wid,c["id"],item,qty,"def"))
            db.execute("UPDATE inventory SET reserved=reserved+? WHERE country_id=? AND item=?",(qty,c["id"],item))
        await q.message.reply_text("موجودی دفاعی رزرو شد. پس از ثبت پاسخ، داوری آماری انجام می‌شود."); return

    if data.startswith(("adm_", "annok:", "annno:", "warok:", "warno:")):
        if uid not in ADMIN_IDS:
            await q.message.reply_text("دسترسی مجاز نیست."); return
        await admin_action(q,context,data); return
    if data=="country":
        if c: await q.message.reply_text(country_report(c),reply_markup=menu())
        else: await q.message.reply_text("هنوز کشوری نداری.",reply_markup=kb([[("تأسیس کشور","create")]]))
    elif data=="economy":
        if not c:return
        await q.message.reply_text(f"💰 اقتصاد {c['name']}\nGDP: {money(c['gdp'])}\nخزانه: {money(c['treasury'])}\nدرآمد روزانه: {money(c['income'])}\nهزینه روزانه: {money(c['expenses'])}\nبدهی: {money(c['debt'])}\nتورم: {c['inflation']:.1f}%\nرضایت: {c['happiness']}/100",
          reply_markup=kb([[("پرداخت مالیات/افزایش درآمد","tax"),("درخواست وام","loan")],[("یک روز اقتصادی","tick")],[("بازگشت","home")]]))
    elif data=="tax":
        if not c:return
        key=f"tax_claim_{c['id']}"; last=float(setting(key,"0"))
        if time.time()-last < 86400:
            await q.message.reply_text("مالیات بازی فقط هر ۲۴ ساعت یک‌بار قابل دریافت است.",reply_markup=menu()); return
        with conn() as db:
            db.execute("UPDATE countries SET treasury=treasury+income*.25,gdp=gdp*1.001 WHERE id=?",(c["id"],))
            db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,str(time.time())))
        await q.message.reply_text("درآمد مالیاتی دوره‌ای به خزانه افزوده شد؛ رشد اقتصادی اندک اعمال شد.",reply_markup=menu())
    elif data=="tick":
        key=f"manual_tick_{c['id']}"; last=float(setting(key,"0"))
        if time.time()-last < 3600:
            await q.message.reply_text("هر کشور فقط هر یک ساعت یک‌بار می‌تواند روز اقتصادی دستی اجرا کند.",reply_markup=menu()); return
        with conn() as db:
            db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,str(time.time())))
        await advance_one(c["id"]); await q.message.reply_text("یک روز اقتصادی اجرا شد.",reply_markup=menu())
    elif data=="loan":
        context.user_data["state"]="loan_amount"; await q.message.reply_text("مبلغ وام اضطراری را به میلیون وارد کن (حداکثر ۵۰۰۰):")
    elif data=="infra":
        if not c:return
        rows=[]
        for k,(n,cost,boost) in INFRA.items(): rows.append([(f"{n} · {cost}M",f"build:{k}")])
        await q.message.reply_text("پروژه‌های عمومی؛ هزینه از خزانه کسر و شاخص زیرساخت/رشد به‌روز می‌شود.",reply_markup=kb(rows+[[("بازگشت","home")]]))
    elif data.startswith("build:"):
        if not c:return
        k=data.split(":",1)[1]
        if k not in INFRA:
            await q.message.reply_text("پروژه نامعتبر است."); return
        n,cost,boost=INFRA[k]
        if c["treasury"]<cost: await q.message.reply_text("خزانه کافی نیست."); return
        with conn() as db:
            db.execute("UPDATE countries SET treasury=treasury-?,infrastructure=min(100,infrastructure+?),happiness=min(100,happiness+1),gdp=gdp*1.002 WHERE id=?",(cost,boost,c["id"]))
            db.execute("INSERT INTO projects(country_id,kind,level) VALUES(?,?,1) ON CONFLICT(country_id,kind) DO UPDATE SET level=level+1",(c["id"],k))
        await q.message.reply_text(f"پروژه {n} ساخته شد.",reply_markup=menu())
    elif data=="industry":
        if not c:return
        rows=[[ (f"{v[0]} · {v[1]}M",f"factory:{k}") ] for k,v in ASSETS.items()]
        await q.message.reply_text("کارخانه‌ها مستقل‌اند؛ هرکدام فقط گروه کالای خودش را تولید می‌کند. سقف و فاصله ساخت از لحظه خرید محاسبه می‌شود.",reply_markup=kb(rows+[[("بازگشت","home")]]))
    elif data.startswith("factory:"):
        if not c:return
        k=data.split(":",1)[1]
        if k not in ASSETS:
            await q.message.reply_text("نوع کارخانه نامعتبر است."); return
        now=time.time(); limit=int(setting("factory_limit","6")); cooldown=int(setting("factory_cooldown","24"))*3600
        with conn() as db:
            fs=db.execute("SELECT * FROM factories WHERE country_id=?",(c["id"],)).fetchall()
            last=max([x["last_built"] for x in fs],default=0)
            if len(fs)>=limit: await q.message.reply_text(f"به سقف {limit} کارخانه رسیده‌ای."); return
            if now-last<cooldown: await q.message.reply_text(f"برای ساخت بعدی {int((cooldown-(now-last))/3600)+1} ساعت صبر کن."); return
            cost=ASSETS[k][1]
            if c["treasury"]<cost: await q.message.reply_text("خزانه کافی نیست."); return
            db.execute("UPDATE countries SET treasury=treasury-? WHERE id=?",(cost,c["id"]))
            db.execute("INSERT INTO factories(country_id,kind,last_built,last_produced) VALUES(?,?,?,?)",(c["id"],k,now,now))
        await q.message.reply_text("کارخانه ثبت شد؛ تولید دوره‌ای آن در اجرای روز اقتصادی انجام می‌شود.",reply_markup=menu())
    elif data=="inventory":
        if not c:return
        with conn() as db:
            inv=db.execute("SELECT * FROM inventory WHERE country_id=?",(c["id"],)).fetchall()
            fs=db.execute("SELECT kind,level FROM factories WHERE country_id=?",(c["id"],)).fetchall()
        text="📦 انبار\n"+"\n".join(f"{ITEMS[x['item']][0]}: {x['qty']} (رزرو: {x['reserved']})" for x in inv)
        text+="\n\n🏭 کارخانه‌ها:\n"+("\n".join(f"{ASSETS[x['kind']][0]} سطح {x['level']}" for x in fs) or "نداری")
        await q.message.reply_text(text,reply_markup=kb([[("ثبت کالا برای فروش","sell"),("بازار","market")],[("بازگشت","home")]]))
    elif data=="sell":
        if not c:return
        await q.message.reply_text("برای ثبت فروش: /sell item_code quantity price\nکدها: air_unit, land_unit, naval_unit, support_unit")
    elif data=="market":
        with conn() as db: offers=db.execute("SELECT m.*,c.name FROM market m JOIN countries c ON c.id=m.seller WHERE status='open'").fetchall()
        await q.message.reply_text("🛒 بازار\n"+("\n".join(f"#{o['id']} {o['name']} · {o['item']} ×{o['qty']} · هر واحد {o['price']}M" for o in offers) or "فعلاً پیشنهادی نیست.")+"\nخرید: /buy شناسه")
    elif data=="defence":
        if not c:return
        power=round(c["readiness"]*.35+c["industry"]*.25+c["infrastructure"]*.2+sum(country_inventory(c["id"]).values())*.2,1)
        await q.message.reply_text(f"شاخص دفاعی بازی: {power}/100\nآمادگی: {c['readiness']}/100\nصنعت: {c['industry']}/100\nاین امتیاز، مدل آماری بازی است و بیانگر توان عملیاتی واقعی نیست.",reply_markup=menu())
    elif data=="diplomacy":
        if not c:return
        with conn() as db: rs=db.execute("SELECT d.*,a.name AS a,b.name AS b FROM diplomacy d JOIN countries a ON a.id=d.from_country JOIN countries b ON b.id=d.to_country WHERE from_country=? OR to_country=?",(c["id"],c["id"])).fetchall()
        await q.message.reply_text("🤝 پیمان‌ها:\n"+("\n".join(f"{r['a']} ↔ {r['b']} · {r['kind']} · {r['status']}" for r in rs) or "پیمانی ثبت نشده.")+"\nدرخواست: /pact country_id نوع_پیمان",reply_markup=menu())
    elif data=="un":
        if not c:return
        with conn() as db: loans=db.execute("SELECT * FROM loans WHERE borrower=? AND status='active'",(c["id"],)).fetchall()
        await q.message.reply_text("🌐 سازمان مللِ بازی\nوام‌ها بازپرداخت دارند و بدهی ثبت می‌شود.\n"+("\n".join(f"مانده {money(x['remaining'])} · قسط {money(x['installment'])}" for x in loans) or "وام فعالی نداری."),reply_markup=kb([[("درخواست وام اضطراری","loan")],[("بازگشت","home")]]))
    elif data=="war":
        if not c:return
        context.user_data["state"]="war_scenario"; await q.message.reply_text("شرح سناریوی رقابتیِ داستانی را بنویس. این بخش فقط نتیجه آماری بازی را محاسبه می‌کند و دستور عملیات واقعی ارائه نمی‌دهد:")
    elif data=="statement":
        if not c:return
        context.user_data["state"]="statement"; await q.message.reply_text("متن بیانیه را بنویس؛ ابتدا برای تأیید ادمین ارسال می‌شود:")
    elif data=="ranking":
        with conn() as db: rs=db.execute("SELECT name,tag,gdp,treasury,industry,infrastructure,readiness,population FROM countries").fetchall()
        by_gdp=sorted(rs,key=lambda x:x["gdp"],reverse=True)[:10]
        by_power=sorted(rs,key=lambda x:(x["industry"]*.25+x["infrastructure"]*.2+x["readiness"]*.2+math.log10(max(1,x["population"]))*5+x["gdp"]**.25),reverse=True)[:10]
        await q.message.reply_text("🏅 رتبه GDP:\n"+("\n".join(f"{i+1}. {x['name']} · {money(x['gdp'])}" for i,x in enumerate(by_gdp)) or "خالی")+"\n\n🌍 قدرت کلی بازی:\n"+"\n".join(f"{i+1}. {x['name']}" for i,x in enumerate(by_power)),reply_markup=menu())
    elif data=="map":
        with conn() as db: rs=db.execute("SELECT flag,name,tag,region FROM countries ORDER BY region,name").fetchall()
        await q.message.reply_text("🗺 فهرست قلمروهای ثبت‌شده (نقشه جغرافیایی گرافیکی در این نسخه پیاده نشده):\n"+("\n".join(f"{x['flag']} {x['name']} [{x['tag']}] — {x['region']}" for x in rs) or "هنوز کشوری ثبت نشده."),reply_markup=menu())
    elif data=="clubs":
        await q.message.reply_text("👥 کلن‌ها: /clubcreate نام_کلن و /clubjoin شناسه_کلن\nمدیریت عضویت با تأیید رهبر کلن انجام می‌شود.",reply_markup=menu())
    elif data=="wc":
        await q.message.reply_text("🏆 جام جهانی بازی: /wcstart (ادمین)، /wcjoin (ثبت کشور)، /wcschedule (برنامه)، /wcresults (نتایج). در این نسخه ثبت‌نام و جدول دوره‌ای فعال است؛ مراحل حذفی هنوز خودکارسازی نشده.",reply_markup=menu())

async def admin_action(q,context,data):
    uid=q.from_user.id
    if data=="adm_ann":
        with conn() as db: rows=db.execute("SELECT a.id,a.body,c.name FROM announcements a JOIN countries c ON c.id=a.country_id WHERE a.status='pending'").fetchall()
        for x in rows: await q.message.reply_text(f"بیانیه #{x['id']} از {x['name']}:\n{x['body']}",reply_markup=kb([[("تأیید","annok:"+str(x["id"])),("رد","annno:"+str(x["id"]))]]))
        if not rows: await q.message.reply_text("صف بیانیه خالی است.")
    elif data.startswith(("annok:","annno:")):
        aid=int(data.split(":")[1]); ok=data.startswith("annok:")
        with conn() as db:
            row=db.execute("SELECT a.*,c.name,c.tag,c.flag,c.leader FROM announcements a JOIN countries c ON c.id=a.country_id WHERE a.id=? AND a.status='pending'",(aid,)).fetchone()
            if not row:return
            db.execute("UPDATE announcements SET status=?,reviewed_by=? WHERE id=?",("approved" if ok else "rejected",uid,aid))
        if ok:
            ch=setting("channel_id",CHANNEL_ID)
            if ch:
                try: await q.get_bot().send_message(int(ch),f"{row['flag']} {row['name']} [{row['tag']}]\nرهبر: {row['leader']}\n\n{row['body']}")
                except Exception as e: await q.message.reply_text(f"تأیید شد اما ارسال کانال ناموفق بود: {e}")
        await q.message.reply_text("بیانیه تأیید شد." if ok else "بیانیه رد شد.")
    elif data=="adm_war":
        with conn() as db: rows=db.execute("SELECT w.*,a.name an,d.name dn FROM wars w JOIN countries a ON a.id=w.attacker JOIN countries d ON d.id=w.defender WHERE w.status='pending_admin'").fetchall()
        for w in rows:
            await q.message.reply_text(f"درخواست #{w['id']}: {w['an']} → {w['dn']}\nبودجه بازی: {w['budget']}M\nسناریو: {w['scenario']}",reply_markup=kb([[("تأیید و آغاز مهلت","warok:"+str(w["id"])),("رد","warno:"+str(w["id"]))]]))
        if not rows: await q.message.reply_text("درخواست معلقی نیست.")
    elif data.startswith(("warok:","warno:")):
        wid=int(data.split(":")[1]); ok=data.startswith("warok:")
        with conn() as db:
            w=db.execute("SELECT * FROM wars WHERE id=? AND status='pending_admin'",(wid,)).fetchone()
            if not w:return
            if ok: db.execute("UPDATE wars SET status='defender_response',approved_by=?,deadline=? WHERE id=?",(uid,time.time()+int(setting("defence_hours","24"))*3600,wid))
            else: db.execute("UPDATE wars SET status='rejected',approved_by=? WHERE id=?",(uid,wid))
        if ok:
            d=country_id(w["defender"])
            try: await q.get_bot().send_message(d["owner"],f"سناریوی #{wid} تأیید شد. برای ثبت پاسخ دفاعی از /defend {wid} استفاده کن. مهلت: {setting('defence_hours','24')} ساعت.")
            except: pass
        await q.message.reply_text("درخواست تأیید شد و مهلت مدافع آغاز شد." if ok else "درخواست رد شد.")
    elif data=="adm_settings":
        await q.message.reply_text(f"مهلت پاسخ: {setting('defence_hours','24')} ساعت\nسقف کارخانه: {setting('factory_limit','6')}\nفاصله ساخت: {setting('factory_cooldown','24')} ساعت\nتغییر: /set key value")
    elif data=="adm_channel": await q.message.reply_text("تنظیم کانال: /set channel_id -1001234567890")
    elif data=="adm_stats":
        with conn() as db:
            n=db.execute("SELECT count(*) n FROM countries").fetchone()["n"]
            wars=db.execute("SELECT count(*) n FROM wars").fetchone()["n"]
        await q.message.reply_text(f"کشورها: {n}\nسناریوهای ثبت‌شده: {wars}")

def country_report(c):
    return (f"{c['flag']} {c['name']} [{c['tag']}]\nنام باستانی: {c['ancient']}\nرهبر: {c['leader']}\nمنطقه: {c['region']}\n"
      f"جمعیت: {c['population']:,}\nGDP بازی: {money(c['gdp'])}\nخزانه: {money(c['treasury'])}\n"
      f"صنعت: {c['industry']}/100 · زیرساخت: {c['infrastructure']}/100 · رضایت: {c['happiness']}/100\nروز جهانی: {c['day']}")

def country_inventory(cid):
    with conn() as db: return {x["item"]:x["qty"]-x["reserved"] for x in db.execute("SELECT * FROM inventory WHERE country_id=?",(cid,))}

async def advance_one(cid):
    now=time.time()
    with conn() as db:
        c=db.execute("SELECT * FROM countries WHERE id=?",(cid,)).fetchone()
        if not c:return
        income=c["gdp"]*.0008*(c["industry"]/60)
        expenses=c["gdp"]*.00055
        treasury=max(0,c["treasury"]+income-expenses)
        net=income-expenses
        db.execute("UPDATE countries SET treasury=?,income=?,expenses=?,gdp=gdp*(1+?),inflation=max(0,min(50,inflation+?)),happiness=max(0,min(100,happiness+?)),day=day+1 WHERE id=?",
          (treasury,income,expenses,0.0004 if net>0 else -0.0005,0.05 if net<0 else -0.03,1 if net>0 else -1,cid))
        for f in db.execute("SELECT * FROM factories WHERE country_id=?",(cid,)).fetchall():
            if now-f["last_produced"]>=86400:
                _,_,group,rate=ASSETS[f["kind"]]
                item={"air":"air_unit","land":"land_unit","naval":"naval_unit","support":"support_unit"}[group]
                db.execute("UPDATE inventory SET qty=qty+? WHERE country_id=? AND item=?",(rate,cid,item))
                db.execute("UPDATE factories SET last_produced=? WHERE id=?",(now,f["id"]))
        # Loan installments are charged when due; missed installments increase arrears/debt.
        for loan in db.execute("SELECT * FROM loans WHERE borrower=? AND status='active' AND due<=?",(cid,now)).fetchall():
            due=min(loan["installment"],loan["remaining"])
            if treasury>=due:
                treasury-=due; remaining=loan["remaining"]-due
                db.execute("UPDATE loans SET remaining=?,due=?,status=? WHERE id=?",(remaining,now+30*86400,"paid" if remaining<=0 else "active",loan["id"]))
                db.execute("UPDATE countries SET debt=max(0,debt-?) WHERE id=?",(due,cid))
            else:
                db.execute("UPDATE loans SET due=?,remaining=remaining*1.01 WHERE id=?",(now+7*86400,loan["id"]))
                db.execute("UPDATE countries SET debt=debt*1.01,happiness=max(0,happiness-1) WHERE id=?",(cid,))
        db.execute("UPDATE countries SET treasury=? WHERE id=?",(treasury,cid))
    await resolve_expired_wars()

async def resolve_expired_wars():
    now=time.time()
    with conn() as db:
        wars=db.execute("SELECT * FROM wars WHERE status='defender_response' AND deadline<=?",(now,)).fetchall()
        for w in wars:
            assets=db.execute("SELECT * FROM war_assets WHERE war_id=?",(w["id"],)).fetchall()
            # Purely abstract score based on registered game resources; no real-world tactics or weapon parameters.
            attacker=country_id(w["attacker"]); defender=country_id(w["defender"])
            a_score=attacker["readiness"]+attacker["industry"]*.25+sum(country_inventory(w["attacker"]).values())*.7+w["budget"]*.01
            d_score=defender["readiness"]+defender["industry"]*.25+sum(country_inventory(w["defender"]).values())*.7
            # Bounded game penalty if no response: never transfers territory or wipes a country.
            if not any(x["side"]=="def" for x in assets):
                penalty=min(defender["treasury"]*.02, max(1,attacker["treasury"]*.005))
                db.execute("UPDATE countries SET treasury=max(0,treasury-?) WHERE id=?",(penalty,w["defender"]))
                db.execute("UPDATE countries SET treasury=treasury+? WHERE id=?",(penalty,w["attacker"]))
            result=("برتری آماری مهاجم" if a_score>d_score else "برتری آماری مدافع" if d_score>a_score else "نتیجه برابر")
            db.execute("UPDATE wars SET status='resolved',result=? WHERE id=?",(result,w["id"]))
            # Release all reserved items; losses are deliberately not simulated in this first safe version.
            for x in assets: db.execute("UPDATE inventory SET reserved=max(0,reserved-?) WHERE country_id=? AND item=?",(x["qty"],x["country_id"],x["item"]))

async def admin_cmd(update,context):
    if update.effective_user.id not in ADMIN_IDS: return await update.message.reply_text("دسترسی مجاز نیست.")
    await update.message.reply_text("پنل مدیریت WWW",reply_markup=admin_kb())

async def advance_cmd(update,context):
    if update.effective_user.id not in ADMIN_IDS: return
    with conn() as db: ids=[x["id"] for x in db.execute("SELECT id FROM countries")]
    for cid in ids: await advance_one(cid)
    await update.message.reply_text(f"یک روز برای {len(ids)} کشور اجرا شد.")

async def set_cmd(update,context):
    if update.effective_user.id not in ADMIN_IDS:return
    if len(context.args)!=2:return await update.message.reply_text("نمونه: /set defence_hours 24")
    key,val=context.args
    allowed={"defence_hours","factory_limit","factory_cooldown","channel_id"}
    if key not in allowed:return await update.message.reply_text("کلید مجاز نیست.")
    if key!="channel_id":
        try: n=int(val)
        except: return await update.message.reply_text("عدد نامعتبر است.")
        if n<1 or n>1000:return await update.message.reply_text("مقدار خارج از محدوده است.")
    with conn() as db: db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,val))
    audit(update.effective_user.id,"setting",f"{key}={val}")
    await update.message.reply_text("تنظیم ذخیره شد.")

async def sell_cmd(update,context):
    c=country(update.effective_user.id)
    if not c or len(context.args)!=3:return await update.message.reply_text("نمونه: /sell air_unit 2 12")
    item=context.args[0]
    try: qty=int(context.args[1]); price=float(context.args[2])
    except:return await update.message.reply_text("مقادیر نامعتبر.")
    if item not in ITEMS or qty<=0 or price<=0:return await update.message.reply_text("کالای نامعتبر.")
    with conn() as db:
        inv=db.execute("SELECT * FROM inventory WHERE country_id=? AND item=?",(c["id"],item)).fetchone()
        if not inv or qty>inv["qty"]-inv["reserved"]:return await update.message.reply_text("موجودی آزاد کافی نیست.")
        db.execute("UPDATE inventory SET reserved=reserved+? WHERE country_id=? AND item=?",(qty,c["id"],item))
        db.execute("INSERT INTO market(seller,item,qty,price,created) VALUES(?,?,?,?,?)",(c["id"],item,qty,price,time.time()))
    await update.message.reply_text("پیشنهاد فروش ثبت شد.")

async def buy_cmd(update,context):
    c=country(update.effective_user.id)
    if not c or len(context.args)!=1:return await update.message.reply_text("نمونه: /buy 4")
    try: oid=int(context.args[0])
    except:return await update.message.reply_text("شناسه نامعتبر.")
    with conn() as db:
        o=db.execute("SELECT * FROM market WHERE id=? AND status='open'",(oid,)).fetchone()
        if not o or o["seller"]==c["id"]:return await update.message.reply_text("پیشنهاد در دسترس نیست.")
        total=o["qty"]*o["price"]
        if c["treasury"]<total:return await update.message.reply_text("خزانه کافی نیست.")
        db.execute("UPDATE countries SET treasury=treasury-? WHERE id=?",(total,c["id"]))
        db.execute("UPDATE countries SET treasury=treasury+? WHERE id=?",(total,o["seller"]))
        db.execute("UPDATE inventory SET qty=qty+? WHERE country_id=? AND item=?",(o["qty"],c["id"],o["item"]))
        db.execute("UPDATE inventory SET qty=qty-?,reserved=max(0,reserved-?) WHERE country_id=? AND item=?",(o["qty"],o["qty"],o["seller"],o["item"]))
        db.execute("UPDATE market SET status='sold' WHERE id=?",(oid,))
    await update.message.reply_text("خرید با موفقیت انجام شد.")

async def defend_cmd(update,context):
    c=country(update.effective_user.id)
    if not c or len(context.args)!=1:return await update.message.reply_text("نمونه: /defend 3")
    try: wid=int(context.args[0])
    except:return await update.message.reply_text("شناسه نامعتبر.")
    with conn() as db:
        w=db.execute("SELECT * FROM wars WHERE id=? AND defender=? AND status='defender_response'",(wid,c["id"])).fetchone()
        inv=db.execute("SELECT * FROM inventory WHERE country_id=?",(c["id"],)).fetchall()
    if not w:return await update.message.reply_text("درخواست دفاعی معتبر یا فعال نیست.")
    rows=[]
    for x in inv:
        free=x["qty"]-x["reserved"]
        if free>0: rows.append([(f"{ITEMS[x['item']][0]} · {free} آزاد",f"assetadd:{wid}:{x['item']}:{free}")])
    await update.message.reply_text(f"ثبت منابع بازی برای پرونده #{wid}؛ انتخاب هر ردیف تمام موجودی آزاد همان کالا را رزرو می‌کند.",reply_markup=kb(rows or [[("موجودی آزاد نداری","noop")]]))

async def pact_cmd(update,context):
    c=country(update.effective_user.id)
    if not c or len(context.args)<2:return await update.message.reply_text("نمونه: /pact 2 trade")
    try: target=int(context.args[0])
    except:return await update.message.reply_text("شناسه کشور نامعتبر.")
    if target==c["id"] or not country_id(target):return await update.message.reply_text("کشور مقصد نامعتبر.")
    kind=" ".join(context.args[1:])[:30]
    with conn() as db: db.execute("INSERT OR IGNORE INTO diplomacy(from_country,to_country,kind,created) VALUES(?,?,?,?)",(c["id"],target,kind,time.time()))
    await update.message.reply_text("درخواست پیمان ثبت شد؛ تا پذیرش طرف مقابل فعال نیست.")

async def pactaccept_cmd(update,context):
    c=country(update.effective_user.id)
    if not c or len(context.args)!=1:return
    try: pid=int(context.args[0])
    except:return
    with conn() as db:
        cur=db.execute("UPDATE diplomacy SET status='active' WHERE id=? AND to_country=? AND status='pending'",(pid,c["id"]))
    await update.message.reply_text("پیمان فعال شد." if cur.rowcount else "درخواست معتبری پیدا نشد.")

async def clubcreate_cmd(update,context):
    c=country(update.effective_user.id); name=" ".join(context.args).strip()
    if not c or not name:return await update.message.reply_text("نمونه: /clubcreate اتحاد شمال")
    try:
        with conn() as db:
            cur=db.execute("INSERT INTO clubs(name,leader_country,created) VALUES(?,?,?)",(name,c["id"],time.time()))
            db.execute("INSERT INTO club_members(club_id,country_id,role) VALUES(?,?,'leader')",(cur.lastrowid,c["id"]))
        await update.message.reply_text(f"کلن ساخته شد. شناسه: {cur.lastrowid}")
    except sqlite3.IntegrityError: await update.message.reply_text("نام کلن تکراری است.")

async def clubjoin_cmd(update,context):
    c=country(update.effective_user.id)
    if not c or len(context.args)!=1:return await update.message.reply_text("نمونه: /clubjoin 2")
    try: cid=int(context.args[0])
    except:return
    with conn() as db:
        if not db.execute("SELECT 1 FROM clubs WHERE id=?",(cid,)).fetchone():return await update.message.reply_text("کلن پیدا نشد.")
        db.execute("INSERT OR IGNORE INTO club_members(club_id,country_id) VALUES(?,?)",(cid,c["id"]))
    await update.message.reply_text("عضویت ثبت شد.")

async def wcstart_cmd(update,context):
    if update.effective_user.id not in ADMIN_IDS:return
    year=int(time.gmtime().tm_year)
    with conn() as db:
        cur=db.execute("INSERT INTO wc(year,status) VALUES(?,'registration')",(year,))
    await update.message.reply_text(f"دوره جام جهانی بازی #{cur.lastrowid} ساخته شد؛ کشورها با /wcjoin ثبت‌نام کنند.")

async def wcjoin_cmd(update,context):
    c=country(update.effective_user.id)
    if not c:return
    with conn() as db:
        t=db.execute("SELECT * FROM wc WHERE status='registration' ORDER BY id DESC LIMIT 1").fetchone()
        if not t:return await update.message.reply_text("ثبت‌نام جام جهانی فعالی نیست.")
        db.execute("INSERT OR IGNORE INTO wc_teams(tournament,country_id) VALUES(?,?)",(t["id"],c["id"]))
    await update.message.reply_text("تیم ملی کشور در جام جهانی بازی ثبت شد.")

async def wcschedule_cmd(update,context):
    with conn() as db:
        t=db.execute("SELECT * FROM wc ORDER BY id DESC LIMIT 1").fetchone()
        if not t:return await update.message.reply_text("جامی ثبت نشده.")
        teams=db.execute("SELECT country_id FROM wc_teams WHERE tournament=?",(t["id"],)).fetchall()
        names={x["id"]:x["name"] for x in db.execute("SELECT id,name FROM countries")}
        if len(teams)<2:return await update.message.reply_text("حداقل دو کشور لازم است.")
        if db.execute("SELECT 1 FROM wc_matches WHERE tournament=?",(t["id"],)).fetchone():return await update.message.reply_text("برنامه قبلاً ساخته شده.")
        ids=[x["country_id"] for x in teams]; random.shuffle(ids)
        if len(ids)%2: ids.append(None)
        half=len(ids)//2
        for rnd in range(len(ids)-1):
            for i in range(half):
                a,b=ids[i],ids[-1-i]
                if a and b: db.execute("INSERT INTO wc_matches(tournament,stage,home,away) VALUES(?,?,?,?)",(t["id"],"league",a,b))
            ids=[ids[0]]+[ids[-1]]+ids[1:-1]
        db.execute("UPDATE wc SET status='scheduled' WHERE id=?",(t["id"],))
        matches=db.execute("SELECT * FROM wc_matches WHERE tournament=?",(t["id"],)).fetchall()
    await update.message.reply_text("برنامه مسابقات ثبت شد:\n"+"\n".join(f"{names[m['home']]} - {names[m['away']]}" for m in matches[:40]))

async def wcplay_cmd(update,context):
    if update.effective_user.id not in ADMIN_IDS:return
    with conn() as db:
        t=db.execute("SELECT * FROM wc ORDER BY id DESC LIMIT 1").fetchone()
        if not t:return
        matches=db.execute("SELECT * FROM wc_matches WHERE tournament=? AND status='scheduled'",(t["id"],)).fetchall()
        for m in matches:
            gh=random.randint(0,4); ga=random.randint(0,4)
            db.execute("UPDATE wc_matches SET gh=?,ga=?,status='played' WHERE id=?",(gh,ga,m["id"]))
            for cid,gf,against,pts in [(m["home"],gh,ga,3 if gh>ga else 1 if gh==ga else 0),(m["away"],ga,gh,3 if ga>gh else 1 if gh==ga else 0)]:
                db.execute("UPDATE wc_teams SET played=played+1,gf=gf+?,ga=ga+?,points=points+? WHERE tournament=? AND country_id=?",(gf,against,pts,t["id"],cid))
        db.execute("UPDATE wc SET status='complete' WHERE id=?",(t["id"],))
        rows=db.execute("SELECT t.*,c.name FROM wc_teams t JOIN countries c ON c.id=t.country_id WHERE tournament=? ORDER BY points DESC,gf-ga DESC,gf DESC",(t["id"],)).fetchall()
    await update.message.reply_text("نتایج شبیه‌سازی شدند؛ جدول:\n"+"\n".join(f"{i+1}. {r['name']} · {r['points']} امتیاز · {r['gf']}:{r['ga']}" for i,r in enumerate(rows)))

async def wcresults_cmd(update,context):
    with conn() as db:
        t=db.execute("SELECT * FROM wc ORDER BY id DESC LIMIT 1").fetchone()
        if not t:return await update.message.reply_text("جامی نیست.")
        rows=db.execute("SELECT t.*,c.name FROM wc_teams t JOIN countries c ON c.id=t.country_id WHERE tournament=? ORDER BY points DESC,gf-ga DESC",(t["id"],)).fetchall()
    await update.message.reply_text("جدول جام:\n"+"\n".join(f"{i+1}. {r['name']} — {r['points']} امتیاز" for i,r in enumerate(rows)))

async def broadcast_cmd(update,context):
    if update.effective_user.id not in ADMIN_IDS:return
    msg=" ".join(context.args)
    if not msg:return await update.message.reply_text("متن پیام را بعد از دستور بنویس.")
    with conn() as db: ids=[x["owner"] for x in db.execute("SELECT owner FROM countries")]
    sent=0
    for uid in ids:
        try: await context.bot.send_message(uid,"📣 پیام مدیریت WWW\n\n"+msg); sent+=1
        except: pass
    await update.message.reply_text(f"ارسال به {sent} کاربر انجام شد.")

async def hourly_world(context: ContextTypes.DEFAULT_TYPE):
    """Advance each country's game economy once per real hour."""
    with conn() as db:
        ids=[r["id"] for r in db.execute("SELECT id FROM countries").fetchall()]
    for cid in ids:
        try:
            await advance_one(cid)
        except Exception:
            log.exception("Hourly update failed for country_id=%s", cid)


async def error_handler(update,context):
    log.exception("Bot error",exc_info=context.error)
    if update and update.effective_message:
        await update.effective_message.reply_text("خطایی رخ داد. داده‌های ذخیره‌شده حفظ شده‌اند؛ دوباره تلاش کن.")

def main():
    if not TOKEN: raise RuntimeError("BOT_TOKEN is missing. Set it in hosting Environment.")
    init_db()
    app=Application.builder().token(TOKEN).build()
    if app.job_queue is None:
        raise RuntimeError("JobQueue unavailable. Install requirements.txt with the job-queue extra.")
    app.job_queue.run_repeating(hourly_world, interval=3600, first=3600, name="www-hourly-world")
    for cmd,fn in [("start",start),("help",help_cmd),("admin",admin_cmd),("advance",advance_cmd),
      ("set",set_cmd),("sell",sell_cmd),("buy",buy_cmd),("defend",defend_cmd),("pact",pact_cmd),
      ("pactaccept",pactaccept_cmd),("clubcreate",clubcreate_cmd),("clubjoin",clubjoin_cmd),
      ("wcstart",wcstart_cmd),("wcjoin",wcjoin_cmd),("wcschedule",wcschedule_cmd),("wcplay",wcplay_cmd),
      ("wcresults",wcresults_cmd),("broadcast",broadcast_cmd)]:
        app.add_handler(CommandHandler(cmd,fn))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,on_text))
    app.add_error_handler(error_handler)
    log.info("WWW is running")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__=="__main__": main()

import telebot
from telebot import types
import json
import time
import threading
import random

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# ======================
# CONFIG
# ======================
TOKEN = "7921907931:AAFDBoSrLPEwBDzoWOKtrfYMn0pK5pHuhtM"
BASE_URL = "https://sakani.sa"
DATA_FILE = "monitored_projects.json"
CHECK_INTERVAL = 45  # ⏱️ كل 45 ثانية

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Mozilla/5.0 (X11; Linux x86_64)",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
]

bot = telebot.TeleBot(TOKEN)

# ======================
# DATA
# ======================
def load_data():
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_data(d):
    with open(DATA_FILE, "w") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

data = load_data()

# ======================
# SCRAPER
# ======================
def get_units_from_project(project_id: str) -> dict:
    units = {}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled"]
            )
            context = browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                viewport={"width": 1280, "height": 800}
            )
            page = context.new_page()
            page.goto(f"{BASE_URL}/app/land-projects/{project_id}", timeout=30000)
            page.wait_for_timeout(4000)

            soup = BeautifulSoup(page.content(), "html.parser")

            for span in soup.find_all("span", class_="text-small"):
                plot = span.get_text(strip=True)
                if "-" not in plot:
                    continue

                a = span.find_parent("a")
                if a and "/app/units/" in a.get("href", ""):
                    units[plot] = "متاح"
                else:
                    units[plot] = "غير متاح"

            browser.close()
    except:
        pass

    return units

# ======================
# MENU
# ======================
def main_menu():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True)
    m.add("➕ إضافة مخطط", "➖ حذف مخطط")
    m.add("📋 عرض المخططات", "📊 حالة مخطط")
    return m

# ======================
# START
# ======================
@bot.message_handler(commands=["start"])
def start(msg):
    bot.send_message(
        msg.chat.id,
        "🏠 *بوت مراقبة سكني*\nاختر من القائمة 👇",
        parse_mode="Markdown",
        reply_markup=main_menu()
    )

# ======================
# ADD PROJECT
# ======================
@bot.message_handler(commands=["addproject"])
def add_project(msg):
    try:
        project = msg.text.split()[1]
    except:
        bot.reply_to(msg, "❌ استخدم:\n/addproject 188")
        return

    user = str(msg.chat.id)
    units = get_units_from_project(project)

    data.setdefault(user, {})[project] = {
        "units": units
    }
    save_data(data)

    bot.reply_to(
        msg,
        f"✅ تمت إضافة المخطط {project}\n"
        f"عدد القطع الحالية: {len(units)}\n"
        "👀 سيتم إشعارك بأي تغيير"
    )

# ======================
# STATUS
# ======================
@bot.message_handler(commands=["checkproject"])
def check_project(msg):
    try:
        project = msg.text.split()[1]
    except:
        bot.reply_to(msg, "❌ استخدم:\n/checkproject 188")
        return

    units = get_units_from_project(project)
    if not units:
        bot.reply_to(msg, "❌ لا توجد قطع حالياً")
        return

    text = f"📊 *حالة المخطط {project}*\n"
    for plot, status in units.items():
        text += f"{plot}: {status}\n"

    bot.send_message(msg.chat.id, text, parse_mode="Markdown")

# ======================
# MENU HANDLERS
# ======================
@bot.message_handler(func=lambda m: m.text == "📊 حالة مخطط")
def m_status(msg):
    bot.reply_to(msg, "✏️ أرسل:\n/checkproject 188")

@bot.message_handler(func=lambda m: m.text == "➕ إضافة مخطط")
def m_add(msg):
    bot.reply_to(msg, "✏️ أرسل:\n/addproject 188")

@bot.message_handler(func=lambda m: m.text == "📋 عرض المخططات")
def m_list(msg):
    user = str(msg.chat.id)
    projects = data.get(user, {})
    if not projects:
        bot.reply_to(msg, "📭 لا توجد مخططات")
        return
    txt = "📋 المخططات:\n" + "\n".join(projects.keys())
    bot.reply_to(msg, txt)

# ======================
# MONITOR (🔥 المهم)
# ======================
def monitor():
    while True:
        for user, projects in data.items():
            for project, info in projects.items():
                old_units = info.get("units", {})
                new_units = get_units_from_project(project)

                old_set = set(old_units.keys())
                new_set = set(new_units.keys())

                # 🆕 قطع جديدة
                for plot in new_set - old_set:
                    bot.send_message(
                        user,
                        f"🆕 قطعة جديدة في المخطط {project}\n{plot} ({new_units[plot]})"
                    )

                # ❌ قطع محذوفة
                for plot in old_set - new_set:
                    bot.send_message(
                        user,
                        f"❌ تم حذف القطعة {plot}\nالمخطط {project}"
                    )

                # 🔄 تغير حالة
                for plot in old_set & new_set:
                    if old_units[plot] != new_units[plot]:
                        bot.send_message(
                            user,
                            f"🔄 تغيرت حالة القطعة {plot}\n"
                            f"{old_units[plot]} ➜ {new_units[plot]}\n"
                            f"المخطط {project}"
                        )

                info["units"] = new_units

        save_data(data)
        time.sleep(CHECK_INTERVAL)

# ======================
# RUN
# ======================
threading.Thread(target=monitor, daemon=True).start()
print("🤖 Bot is running...")
bot.infinity_polling()


import sqlite3
import logging
import random
import string
from aiogram import Bot, Dispatcher, types
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils import executor

# ===== CONFIG =====
TOKEN = "8596442711:AAEQIiXFCImmZdcMsnIBL7JvVn5pT1_P3Fw"
ADMIN_ID = 7493287186

logging.basicConfig(level=logging.INFO)

bot = Bot(token=TOKEN)
dp = Dispatcher(bot)

# ===== DATABASE =====
conn = sqlite3.connect("database.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS movies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    code TEXT,
    file_id TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    free_count INTEGER DEFAULT 0,
    is_vip INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS promo (
    code TEXT,
    uses INTEGER,
    max_uses INTEGER
)
""")

conn.commit()

# ===== PROMO INIT =====
cursor.execute("SELECT * FROM promo WHERE code='Acalog'")
if not cursor.fetchone():
    cursor.execute("INSERT INTO promo VALUES ('Acalog', 0, 6)")
    conn.commit()

# ===== FUNCTIONS =====

def add_user(user_id):
    cursor.execute("INSERT OR IGNORE INTO users (id) VALUES (?)", (user_id,))
    conn.commit()

def get_user(user_id):
    cursor.execute("SELECT * FROM users WHERE id=?", (user_id,))
    return cursor.fetchone()

def update_user(user_id, free_count=None, is_vip=None):
    if free_count is not None:
        cursor.execute("UPDATE users SET free_count=? WHERE id=?", (free_count, user_id))
    if is_vip is not None:
        cursor.execute("UPDATE users SET is_vip=? WHERE id=?", (is_vip, user_id))
    conn.commit()

def use_promo(code, user_id):
    cursor.execute("SELECT * FROM promo WHERE code=?", (code,))
    promo = cursor.fetchone()

    if not promo:
        return "invalid"

    if promo[1] >= promo[2]:
        return "limit"

    update_user(user_id, free_count=10, is_vip=1)

    cursor.execute("UPDATE promo SET uses=uses+1 WHERE code=?", (code,))
    conn.commit()

    return "ok"

def add_movie(name, code, file_id):
    cursor.execute("INSERT INTO movies (name, code, file_id) VALUES (?, ?, ?)",
                   (name, code, file_id))
    conn.commit()

def get_movie_by_code(code):
    cursor.execute("SELECT * FROM movies WHERE code=?", (code,))
    return cursor.fetchone()

def search_movie(name):
    cursor.execute("SELECT * FROM movies WHERE name LIKE ?", ('%'+name+'%',))
    return cursor.fetchall()

def get_stats():
    cursor.execute("SELECT COUNT(*) FROM users")
    users = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM movies")
    movies = cursor.fetchone()[0]

    return users, movies

def generate_code():
    return ''.join(random.choices(string.digits, k=4))

# ===== UI =====
menu = ReplyKeyboardMarkup(resize_keyboard=True)
menu.add(KeyboardButton("🔍 Qidirish"), KeyboardButton("🎟 Kod"))
menu.add(KeyboardButton("🎁 Promo"), KeyboardButton("🍿 Yangi kinolar"))

# ===== STATES =====
user_state = {}

# ===== BOT =====

@dp.message_handler(commands=['start'])
async def start(msg: types.Message):
    add_user(msg.from_user.id)
    await msg.answer("🎬 Kino botga xush kelibsiz!", reply_markup=menu)

@dp.message_handler(lambda msg: msg.text == "🎁 Promo")
async def promo_btn(msg: types.Message):
    user_state[msg.from_user.id] = "promo"
    await msg.answer("🎁 Promokodni kiriting")

@dp.message_handler(lambda msg: msg.text == "🔍 Qidirish")
async def search_btn(msg: types.Message):
    user_state[msg.from_user.id] = "search"
    await msg.answer("🎬 Kino nomini yozing")

@dp.message_handler(lambda msg: msg.text == "🎟 Kod")
async def code_btn(msg: types.Message):
    user_state[msg.from_user.id] = "code"
    await msg.answer("🎟 Kodni kiriting")

@dp.message_handler(lambda msg: msg.text == "🍿 Yangi kinolar")
async def new_movies(msg: types.Message):
    movies = search_movie("")
    text = "🍿 Yangi kinolar:\n\n"
    for m in movies[-5:]:
        text += f"{m[1]} | Kod: {m[2]}\n"
    await msg.answer(text)

# ===== ADMIN =====

@dp.message_handler(commands=['add'])
async def add(msg: types.Message):
    if msg.from_user.id != ADMIN_ID:
        return
    user_state[msg.from_user.id] = "add"
    await msg.answer("Kino nomini yozing")

@dp.message_handler(commands=['vip'])
async def give_vip(msg: types.Message):
    if msg.from_user.id != ADMIN_ID:
        return
    try:
        user_id = int(msg.text.split()[1])
        update_user(user_id, is_vip=1)
        await msg.answer("✅ VIP berildi")
    except:
        await msg.answer("❌ Format: /vip user_id")

@dp.message_handler(commands=['stat'])
async def stat(msg: types.Message):
    if msg.from_user.id != ADMIN_ID:
        return
    users, movies = get_stats()
    await msg.answer(f"👥 Users: {users}\n🎬 Kinolar: {movies}")

# ===== TEXT HANDLER =====

@dp.message_handler(content_types=['text'])
async def handle_text(msg: types.Message):
    uid = msg.from_user.id

    if uid in user_state:

        # PROMO
        if user_state[uid] == "promo":
            result = use_promo(msg.text, uid)
            if result == "ok":
                await msg.answer("🎉 Promo aktiv! 10 ta kino + VIP!")
            elif result == "limit":
                await msg.answer("❌ Promo tugagan")
            else:
                await msg.answer("❌ Noto‘g‘ri promo")
            return

        # SEARCH
        if user_state[uid] == "search":
            results = search_movie(msg.text)
            if results:
                res = "🎬 Natijalar:\n"
                for m in results:
                    res += f"{m[1]} | Kod: {m[2]}\n"
                await msg.answer(res)
            else:
                await msg.answer("❌ Topilmadi")
            return

        # CODE
        if user_state[uid] == "code":
            user = get_user(uid)
            movie = get_movie_by_code(msg.text)

            if movie:
                if user[2] == 1 or user[1] > 0:
                    await msg.answer_video(movie[3], caption=movie[1])

                    if user[2] == 0:
                        update_user(uid, free_count=user[1]-1)
                else:
                    await msg.answer("❌ Limit tugagan yoki VIP emas")
            else:
                await msg.answer("❌ Noto‘g‘ri kod")
            return

        # ADD
        if user_state[uid] == "add":
            code = generate_code()
            user_state[uid] = {"name": msg.text, "code": code}
            await msg.answer(f"🎟 Kod: {code}\nEndi video yuboring")
            return

@dp.message_handler(content_types=['video'])
async def handle_video(msg: types.Message):
    uid = msg.from_user.id

    if uid in user_state and isinstance(user_state[uid], dict):
        data = user_state[uid]
        add_movie(data["name"], data["code"], msg.video.file_id)
        user_state.pop(uid)
        await msg.answer("✅ Kino qo‘shildi!")

# ===== START =====
if __name__ == "__main__":
    executor.start_polling(dp, skip_updates=True)
import logging
import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

BOT_TOKEN     = "8782008228:AAFkwGk9qg07PLAM03zj0KcPKWL_w1xqlmY"
ADMIN_ID      = 8877655854
JAMI_RAQAMLAR = 4000

logging.basicConfig(level=logging.INFO)
DB = "bot.db"

def init_db():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id     INTEGER PRIMARY KEY,
            username    TEXT,
            full_name   TEXT,
            status      TEXT DEFAULT 'pending',
            raqam       INTEGER DEFAULT NULL,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    con.commit()
    con.close()

def get_user(user_id):
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    con.close()
    return row

def register_user(user_id, username, full_name):
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO users (user_id, username, full_name) VALUES (?,?,?)",
        (user_id, username, full_name)
    )
    con.commit()
    con.close()

def next_raqam():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users WHERE raqam IS NOT NULL")
    count = cur.fetchone()[0]
    con.close()
    return count + 1

def approve_user(user_id):
    raqam = next_raqam()
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute(
        "UPDATE users SET status='approved', raqam=? WHERE user_id=?",
        (raqam, user_id)
    )
    con.commit()
    con.close()
    return raqam

def reject_user(user_id):
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("UPDATE users SET status='rejected' WHERE user_id=?", (user_id,))
    con.commit()
    con.close()

def all_users_count():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users WHERE status='approved'")
    c = cur.fetchone()[0]
    con.close()
    return c

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register_user(user.id, user.username or "", user.full_name or "")
    row = get_user(user.id)
    if row and row[3] == 'approved':
        await update.message.reply_text(
            f"✅ Siz allaqachon ro'yxatdansiz!\n🔢 Raqamingiz: *{row[4]}*",
            parse_mode="Markdown"
        )
        return
    if row and row[3] == 'pending':
        await update.message.reply_text("⏳ To'lovingiz tekshirilmoqda. Iltimos kuting.")
        return
    total = all_users_count()
    if total >= JAMI_RAQAMLAR:
        await update.message.reply_text("❌ Barcha raqamlar tarqatildi. Joy qolmadi.")
        return
    text = (
        f"👋 Salom, *{user.full_name}*!\n\n"
        f"📋 Ro'yxatdan o'tish uchun quyidagi kartalardan biriga to'lov qiling:\n\n"
        f"💳 *UzCard:* `5614 6818 1219 4615`\n"
        f"💳 *Visa:* `4231 2000 8362 0335`\n"
        f"👤 Egasi: Niyozmetov Zafarbek\n\n"
        f"✅ To'lov qilgach *screenshot* yuboring!\n"
        f"Admin tasdiqlasa, sizga raqam beriladi.\n\n"
        f"📊 {total}/{JAMI_RAQAMLAR} raqam berilgan"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

async def photo_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    row = get_user(user.id)
    if not row:
        await update.message.reply_text("Iltimos /start bosing.")
        return
    if row[3] == 'approved':
        await update.message.reply_text(f"✅ Raqamingiz: *{row[4]}*", parse_mode="Markdown")
        return
    if row[3] == 'rejected':
        await update.message.reply_text("❌ So'rovingiz rad etilgan. Admin bilan bog'laning.")
        return
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"approve_{user.id}"),
        InlineKeyboardButton("❌ Rad etish", callback_data=f"reject_{user.id}")
    ]])
    await ctx.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=update.message.photo[-1].file_id,
        caption=f"📸 Yangi to'lov!\n👤 {user.full_name}\n🆔 {user.id}\n📱 @{user.username or 'yoq'}",
        reply_markup=keyboard
    )
    await update.message.reply_text("✅ Screenshot adminga yuborildi. Tasdiqlanishini kuting.")

async def callback_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_ID:
        return
    action, uid = query.data.split("_", 1)
    uid = int(uid)
    if action == "approve":
        raqam = approve_user(uid)
        await query.edit_message_caption(query.message.caption + f"\n\n✅ TASDIQLANDI — Raqam: {raqam}")
        await ctx.bot.send_message(
            uid,
            f"🎉 To'lovingiz tasdiqlandi!\n\n🔢 Sizning raqamingiz: *{raqam}*\n\nTabriklaymiz!",
            parse_mode="Markdown"
        )
    elif action == "reject":
        reject_user(uid)
        await query.edit_message_caption(query.message.caption + "\n\n❌ RAD ETILDI")
        await ctx.bot.send_message(uid, "❌ To'lovingiz tasdiqlanmadi. To'g'ri screenshot yuboring.")

async def stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users WHERE status='approved'")
    a = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM users WHERE status='pending'")
    p = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM users WHERE status='rejected'")
    r = cur.fetchone()[0]
    con.close()
    await update.message.reply_text(
        f"📊 *Statistika:*\n\n✅ Tasdiqlangan: {a}/{JAMI_RAQAMLAR}\n⏳ Kutayotgan: {p}\n❌ Rad etilgan: {r}\n📦 Qolgan: {JAMI_RAQAMLAR - a}",
        parse_mode="Markdown"
    )

def main():
    init_db()
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(CallbackQueryHandler(callback_handler))
    print("✅ Bot ishga tushdi!")
    app.run_polling()

if __name__ == "__main__":
    main()

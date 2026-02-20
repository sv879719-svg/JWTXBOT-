import json
import time
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)
from backend import process_accounts

BOT_TOKEN = "8580037972:AAGXVCWJbU0v0oGF8gCWixsfWTfjqgqTYDY"

ADMIN_IDS = {7478142151}
OWNER_USERNAME = "@UjjawalXsarkar"

VIP_DB = "vip_users.json"
LIMIT_DB = "user_limits.json"

RESET_TIME = 12 * 60 * 60
TOTAL_ROUNDS = 7
FREE_SESSIONS = {}

# ---------------- JSON UTILS ----------------
def load_json(f):
    try:
        with open(f, "r") as x:
            return json.load(x)
    except:
        return {}

def save_json(f, d):
    with open(f, "w") as x:
        json.dump(d, x, indent=2)

def is_vip(uid):
    v = load_json(VIP_DB)
    return v.get(str(uid), 0) > int(time.time())

# ---------------- LIMIT ----------------
def check_limit(uid, vip, admin):
    if admin:
        return True

    db = load_json(LIMIT_DB)
    now = int(time.time())
    u = db.get(str(uid), {"count": 0, "reset": now + RESET_TIME})

    if now >= u["reset"]:
        u = {"count": 0, "reset": now + RESET_TIME}

    limit = 10 if vip else 1
    if u["count"] >= limit:
        db[str(uid)] = u
        save_json(LIMIT_DB, db)
        return False

    u["count"] += 1
    db[str(uid)] = u
    save_json(LIMIT_DB, db)
    return True

# ---------------- START ----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid in ADMIN_IDS:
        txt = "👑 OWNER MODE\nUnlimited"
    elif is_vip(uid):
        txt = "⚡ VIP USER\n10 uploads / 12 hrs"
    else:
        txt = "🙂 FREE USER\n1 upload / 12 hrs\n🔐 Verification Required"
    await update.message.reply_text(txt)

# ---------------- FILE ----------------
async def handle_json(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    vip = is_vip(uid)
    admin = uid in ADMIN_IDS

    if not check_limit(uid, vip, admin):
        if vip:
            await update.message.reply_text("❌ VIP limit reached\nTry after 12 hours")
        else:
            await update.message.reply_text("❌ Free limit used\nBuy VIP")
        return

    file = await update.message.document.get_file()
    raw = await file.download_as_bytearray()

    try:
        data = json.loads(raw.decode())
    except:
        await update.message.reply_text("❌ Invalid JSON")
        return

    accounts = []
    for o in data:
        u = str(o.get("uid", "")).strip()
        p = str(o.get("password", "")).strip()
        if u.startswith("4") and u.isdigit() and p:
            accounts.append({"uid": u, "password": p})

    if not accounts:
        await update.message.reply_text("❌ No valid accounts")
        return

    if vip or admin:
        await start_processing(update, accounts, True)
    else:
        FREE_SESSIONS[uid] = {
            "accounts": accounts,
            "round": 1,
            "chat_id": update.effective_chat.id
        }
        await send_verify(update.effective_chat.id, 1, context)

# ---------------- VERIFICATION ----------------
async def send_verify(chat_id, round_no, context):
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            f"✅ VERIFY {round_no}/{TOTAL_ROUNDS}",
            callback_data="verify"
        )]
    ])
    await context.bot.send_message(
        chat_id,
        f"🔐 Verification {round_no}/{TOTAL_ROUNDS}",
        reply_markup=kb
    )

async def animate_verify(msg):
    for i in range(10):
        bar = "🟩" * (i + 1) + "⬛" * (9 - i)
        await msg.edit_text(f"⏳ Verifying...\n\n{bar}")
        await asyncio.sleep(3)

async def verify_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    uid = q.from_user.id
    s = FREE_SESSIONS.get(uid)

    if not s:
        await q.answer("Expired")
        return

    await q.answer()
    await animate_verify(q.message)

    if s["round"] < TOTAL_ROUNDS:
        s["round"] += 1
        await send_verify(s["chat_id"], s["round"], context)
    else:
        await context.bot.send_message(
            s["chat_id"],
            "✅ Verification Complete\n🚀 Processing started"
        )
        await start_processing(
            await context.bot.send_message(s["chat_id"], "🟢 Starting..."),
            s["accounts"],
            False
        )
        del FREE_SESSIONS[uid]

# ---------------- DASHBOARD ----------------
def bar(d, t, l=12):
    f = int(l * d / t)
    return "🟩" * f + "⬛" * (l - f)

async def start_processing(msg, accounts, vip):
    dash = msg

    async def progress(done, total, st):
        try:
            await dash.edit_text(
                "🟢 LIVE DASHBOARD\n\n"
                f"{bar(done,total)}\n\n"
                f"Total: {total}\nDone: {done}\n\n"
                f"✅ Success: {st['success']}\n"
                f"❌ Fail: {st['fail']}\n"
                f"🛑 Error: {st['server_error']}\n\n"
                f"⚡ Speed: {st['speed']}\n"
                f"⏳ Remaining: {st['remaining']} sec"
            )
        except:
            pass

    tokens = await process_accounts(accounts, progress, vip)

    with open("Jwt token.json", "w") as f:
        json.dump(tokens, f, indent=2)

    await dash.reply_document(
        document=open("Jwt token.json", "rb"),
        caption=f"✅ Done | Tokens: {len(tokens)}"
    )

# ---------------- MAIN ----------------
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Document.MimeType("application/json"), handle_json))
    app.add_handler(CallbackQueryHandler(verify_cb, pattern="verify"))

    print("🤖 Bot running (verification fixed)")
    app.run_polling()

if __name__ == "__main__":
    main()
# ===================== main.py =====================
# يعمل مع python-telegram-bot >= 21.0
import os, json, logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatType
from telegram.error import Forbidden, BadRequest
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

logging.basicConfig(level=logging.INFO)

# 1) حط التوكن إمّا بمتغيّر بيئي BOT_TOKEN أو مباشرةً هنا:
BOT_TOKEN = "7706159005:AAE1HzeUEcbVlKb0kiK_rm4LiuhS-4zIG6k"
# 2) ملف تخزين ربط الكروبات (يبقى بعد إعادة التشغيل)
GROUPS_FILE = "groups.json"
VALID_STAGES = {"3", "4", "5"}
VALID_LETTERS = {"A", "B", "C"}

def load_group_map():
    try:
        with open(GROUPS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # ضمن وجود مفاتيح المراحل الأساسية
        for s in VALID_STAGES:
            data.setdefault(s, {})
        return data
    except Exception:
        return {s: {} for s in VALID_STAGES}

def save_group_map(d):
    with open(GROUPS_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

GROUP_MAP = load_group_map()

# 3) القوائم
STAGE_BUTTONS = [
    [InlineKeyboardButton("🎓 مرحلة ثالثة", callback_data="stage:3")],
    [InlineKeyboardButton("🎓 مرحلة رابعة", callback_data="stage:4")],
    [InlineKeyboardButton("🎓 مرحلة خامسة", callback_data="stage:5")],
]
LETTER_BUTTONS = [[
    InlineKeyboardButton("A", callback_data="letter:A"),
    InlineKeyboardButton("B", callback_data="letter:B"),
    InlineKeyboardButton("C", callback_data="letter:C"),
]]
def markup(rows): 
    return InlineKeyboardMarkup(rows)

# ========== أوامر عامة ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("أهلين 🌸\nاختَر المرحلة:", reply_markup=markup(STAGE_BUTTONS))

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "الخطوات: /start → اختَر المرحلة → اختَر A/B/C → ارسل PDF كردّ (Reply) على رسالة الطلب مع الاسم وقياس الشيت.\n"
        "ربط الكروبات بدون ID: داخل الكروب اكتب /bind 3 A (أو 4/5 و A/B/C) أو من الخاص حوّل رسالة من الكروب ثم /bind 3 A."
    )

# يرجّع Chat ID (يدعم الرسائل المحوّلة من كروب/قناة)
async def id_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    if m and m.forward_from_chat:
        chat = m.forward_from_chat
        await m.reply_text(f"Forwarded from: {chat.title}\nChat ID: {chat.id}")
        return
    chat = update.effective_chat
    await m.reply_text(f"Chat title: {chat.title}\nChat ID: {chat.id}")

# يفحص هل البوت يقدر يرسل داخل هذا الكروب/القناة
async def check_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    try:
        await context.bot.send_message(chat_id=chat.id, text="✅ أقدر أرسل هنا.")
    except (Forbidden, BadRequest) as e:
        try:
            await context.bot.send_message(
                chat_id=update.effective_user.id,
                text=(
                    "❌ ما أقدر أرسل داخل هذا الكروب/القناة.\n"
                    f"السبب: {e}\n\n"
                    "الحلول:\n"
                    "• إذا الكروب للمشرفين فقط: خلّيني **أدمن**.\n"
                    "• إذا إرسال الأعضاء مقفول: فعّل **Send Messages** أو خلّيني **أدمن**.\n"
                    "• إذا قناة: لازم أكون **أدمن** مع صلاحية النشر.\n"
                )
            )
        except Exception:
            pass

# ========== ربط/فك ربط الكروبات بدون كتابة ID =========
def _norm_stage(s: str): return s.strip()
def _norm_letter(l: str): return l.strip().upper()

# يسمح بالربط من داخل الكروب، أو من الخاص إذا الرسالة محوّلة من الكروب
async def bind_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    chat = update.effective_chat
    target_chat = None

    # (1) داخل الكروب/السوبركروب
    if chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        target_chat = chat
    # (2) من الخاص مع رسالة محوّلة من الكروب
    elif m and m.forward_from_chat:
        target_chat = m.forward_from_chat

    if not target_chat:
        await m.reply_text(
            "استعمل الأمر داخل الكروب المطلوب، أو حوِّل لي رسالة من الكروب ثم اكتب:\n"
            "`/bind <مرحلة> <نوع>` مثال: `/bind 3 A`",
            parse_mode="Markdown"
        )
        return

    if len(context.args) != 2:
        await m.reply_text("الصيغة: `/bind <مرحلة> <نوع>` مثال: `/bind 3 A`", parse_mode="Markdown")
        return

    stage = _norm_stage(context.args[0])
    letter = _norm_letter(context.args[1])

    if stage not in VALID_STAGES or letter not in VALID_LETTERS:
        await m.reply_text("القيم المسموحة: المراحل 3/4/5 والأنواع A/B/C.")
        return

    GROUP_MAP.setdefault(stage, {})[letter] = target_chat.id
    save_group_map(GROUP_MAP)
    await m.reply_text(
        f"✅ تم ربط هذا الكروب لـ المرحلة {stage} — النوع {letter}\n"
        f"({target_chat.title or ''} | Chat ID محفوظ)"
    )

# فك الربط (من نفس الكروب أو من الخاص برسالة محوّلة منه)
async def unbind_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    chat = update.effective_chat
    source_chat = None

    if chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        source_chat = chat
    elif m and m.forward_from_chat:
        source_chat = m.forward_from_chat

    if len(context.args) != 2:
        await m.reply_text("الصيغة: `/unbind <مرحلة> <نوع>` مثال: `/unbind 3 A`", parse_mode="Markdown")
        return

    stage = _norm_stage(context.args[0]); letter = _norm_letter(context.args[1])

    if stage in GROUP_MAP and letter in GROUP_MAP[stage]:
        # إذا وفّرت مصدر الكروب، تأكد هو نفسه المرتبط
        if source_chat and GROUP_MAP[stage][letter] != source_chat.id:
            await m.reply_text("هذا الأمر لازم يتنفّذ من نفس الكروب المرتبط أو برسالة محوّلة منه.")
            return
        GROUP_MAP[stage].pop(letter)
        save_group_map(GROUP_MAP)
        await m.reply_text(f"🗑 تم فك الربط عن المرحلة {stage} — النوع {letter}.")
    else:
        await m.reply_text("ماكو ربط مسجل لهذي المرحلة/النوع.")

# عرض الربوط الحالية
async def listgroups_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lines = ["🔗 الربوط الحالية:"]
    empty = True
    for s in sorted(VALID_STAGES):
        for l in sorted(VALID_LETTERS):
            cid = GROUP_MAP.get(s, {}).get(l)
            if cid:
                lines.append(f"• مرحلة {s} — {l}: `{cid}`")
                empty = False
    if empty:
        lines.append("— لا يوجد ربط مسجل —")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

# ========== أزرار القوائم ==========
async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    data = q.data
    await q.answer()

    # اختيار المرحلة
    if data.startswith("stage:"):
        stage = data.split(":")[1]
        context.user_data["stage"] = stage
        context.user_data.pop("letter", None)
        context.user_data.pop("prompt_id", None)
        await q.edit_message_text(
            f"اخترت المرحلة: {stage}\nهسه اختار النوع:",
            reply_markup=markup(LETTER_BUTTONS)
        )
        return

    # اختيار النوع A/B/C
    if data.startswith("letter:"):
        letter = data.split(":")[1]
        context.user_data["letter"] = letter
        prompt = (
            f"تمام ✅\n"
            f"المرحلة: {context.user_data.get('stage')} — النوع: {letter}\n\n"
            "🔻 رجاءً **ارسل ملفك بصيغة PDF فقط** كردّ (Reply) على هذه الرسالة،\n"
            "واكتب بالوصف (Caption) **اسمك** و **قياس الشيت**."
        )
        sent = await q.message.reply_text(prompt, parse_mode="Markdown")
        context.user_data["prompt_id"] = sent.message_id
        return

# ========== استقبال ملفات ==========
async def on_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ud = context.user_data
    prompt_id = ud.get("prompt_id")

    # لازم يكون ردّ على رسالة الطلب نفسها
    if not prompt_id or not update.message.reply_to_message or \
       update.message.reply_to_message.message_id != prompt_id:
        await update.message.reply_text("📌 ارفع الـ PDF كردّ (Reply) على رسالة الطلب. اكتب /start للبدء من جديد.")
        return

    doc = update.message.document
    mime = (doc.mime_type or "").lower() if doc else ""
    name = (doc.file_name or "") if doc else ""
    if not doc or (mime != "application/pdf" and not name.lower().endswith(".pdf")):
        await update.message.reply_text("⚠️ الملف لازم يكون **PDF** فقط. ارفع الملف من جديد بصيغة PDF.")
        return

    caption = (update.message.caption or "").strip()
    if not caption:
        await update.message.reply_text("✍️ اكتب **اسمك وقياس الشيت** ضمن وصف الملف (Caption) وارفعه من جديد.")
        return

    stage = ud.get("stage"); letter = (ud.get("letter") or "").upper()
    target_chat_id = GROUP_MAP.get(stage, {}).get(letter)

    if not target_chat_id:
        await update.message.reply_text(
            "⚙️ ماكو ربط محفوظ لهذي المرحلة/النوع.\n"
            "ادخل الكروب المطلوب واكتب:  /bind <مرحلة> <نوع>  مثال:  /bind 3 A"
        )
        return

    # أرسل الـ PDF إلى كروب المرحلة/النوع
    user = update.effective_user
    who = (f"@{user.username}" if user and user.username else f"{user.full_name if user else ''}").strip()
    out_caption = (
        "🚚 تسليم جديد\n"
        f"المرحلة: {stage} — النوع: {letter}\n"
        f"الطالب: {who or '—'}\n"
        f"المعلومات (الاسم + قياس الشيت): {caption}"
    )
    await context.bot.send_document(chat_id=target_chat_id, document=doc.file_id, caption=out_caption)

    await update.message.reply_text("تم إرسال ملفك إلى الكروب الخاص ✔️ شكراً.")
    ud.pop("prompt_id", None)

# ========== أي نص/شيء آخر ==========
async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("prompt_id"):
        await update.message.reply_text("📄 المطلوب: **PDF** كردّ (Reply) على رسالة الطلب.")
        return
    await update.message.reply_text("اكتب /start للبدء.")

# ========== بناء التطبيق ==========
def build_app() -> Application:
    if not BOT_TOKEN or ":" not in BOT_TOKEN or "PUT_YOUR_TOKEN_HERE" in BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN مفقود/غير صحيح. خزّنه بمتغيّر بيئي أو اكتبه داخل الملف.")
    app = Application.builder().token(BOT_TOKEN).build()

    # أوامر
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("id", id_cmd))          # اختياري: لمعرفة Chat ID
    app.add_handler(CommandHandler("check", check_cmd))     # فحص صلاحية الإرسال
    app.add_handler(CommandHandler("bind", bind_cmd))       # ربط هذا الكروب لمرحلة/نوع
    app.add_handler(CommandHandler("unbind", unbind_cmd))   # فك الربط
    app.add_handler(CommandHandler("listgroups", listgroups_cmd))  # عرض الربوط

    # أزرار
    app.add_handler(CallbackQueryHandler(on_button))
    # مستندات ثم نصوص
    app.add_handler(MessageHandler(filters.Document.ALL, on_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    return app

# ========== التشغيل ==========
if __name__ == "__main__":
    build_app().run_polling(close_loop=False)
# =================== نهاية الملف =====================

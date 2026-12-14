import asyncio, json, os, random
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, PollAnswer, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, MenuButtonWebApp

QS = json.load(open(os.path.join(os.path.dirname(__file__), "questions.json"), encoding="utf-8"))
bot = Bot(os.environ["BOT_TOKEN"])
dp = Dispatcher()
WEBAPP_URL = os.environ.get("WEBAPP_URL")
S = {}      # user_id -> состояние теста
POLLS = {}  # poll_id -> user_id

def menu():
    b = lambda t, d: [InlineKeyboardButton(text=t, callback_data=d)]
    rows = []
    if WEBAPP_URL:
        rows.append([InlineKeyboardButton(text="📱 Открыть тренажёр", web_app=WebAppInfo(url=WEBAPP_URL))])
    return InlineKeyboardMarkup(inline_keyboard=rows + [
        b("20 случайных вопросов", "go:20"),
        b("50 случайных вопросов", "go:50"),
        b(f"Все {len(QS)} вопросов", "go:all")])

@dp.message(Command("start"))
async def start(m: Message):
    await m.answer("Тренажёр по религиоведению. Выбери режим. Правильный ответ загорится зелёным, "
                   "неправильный красным, и под ответом будет объяснение.\n/stop — прервать тест", reply_markup=menu())

@dp.message(Command("stop"))
async def stop(m: Message):
    S.pop(m.from_user.id, None)
    await m.answer("Тест остановлен.", reply_markup=menu())

@dp.callback_query(F.data.startswith("go:"))
async def go(c: CallbackQuery):
    arg = c.data[3:]
    ids = list(range(len(QS)))
    if arg == "wrong":
        ids = S.get(c.from_user.id, {}).get("wrong", [])
        if not ids:
            return await c.answer("Ошибок нет", show_alert=True)
    random.shuffle(ids)
    if arg.isdigit():
        ids = ids[:int(arg)]
    S[c.from_user.id] = {"ids": ids, "i": 0, "score": 0, "wrong": [], "cur": None, "chat": c.message.chat.id}
    await c.answer()
    await send_q(c.from_user.id)

async def send_q(uid):
    st = S[uid]
    if st["i"] >= len(st["ids"]):
        n = len(st["ids"])
        kb = None
        if st["wrong"]:
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"Повторить ошибки ({len(st['wrong'])})", callback_data="go:wrong")],
                                                       [InlineKeyboardButton(text="В начало", callback_data="home")]])
        else:
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="В начало", callback_data="home")]])
        wrong = st["wrong"]
        await bot.send_message(st["chat"], f"Готово! Верно: {st['score']} из {n} ({round(st['score']/n*100)}%)", reply_markup=kb)
        st["ids"] = []
        return
    qid = st["ids"][st["i"]]
    q = QS[qid]
    order = list(range(len(q["o"])))
    random.shuffle(order)
    opts = [q["o"][k][:100] for k in order]
    msg = await bot.send_poll(
        st["chat"], f"{st['i']+1}/{len(st['ids'])}. {q['q']}"[:300], opts, type="quiz", is_anonymous=False,
        correct_option_id=order.index(q["c"]), explanation=q["e"][:200])
    st["cur"] = (qid, order.index(q["c"]))
    POLLS[msg.poll.id] = uid

@dp.poll_answer()
async def answer(p: PollAnswer):
    uid = POLLS.pop(p.poll_id, None)
    st = S.get(uid)
    if not st or not st["cur"]:
        return
    qid, correct = st["cur"]
    if p.option_ids and p.option_ids[0] == correct:
        st["score"] += 1
    else:
        st["wrong"].append(qid)
    st["i"] += 1
    await asyncio.sleep(2)  # чтобы успеть прочитать объяснение
    await send_q(uid)

@dp.callback_query(F.data == "home")
async def home(c: CallbackQuery):
    await c.answer()
    await c.message.answer("Выбери режим:", reply_markup=menu())

async def main():
    if WEBAPP_URL:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Тренажёр", web_app=WebAppInfo(url=WEBAPP_URL)))
    await dp.start_polling(bot)

asyncio.run(main())

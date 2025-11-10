# advanced_task_bot.py
import sqlite3
import datetime
from aiogram import Bot, Dispatcher, types, executor
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup

TOKEN = "TELEGRAM_TOKEN"  # вставьте токен от BotFather

bot = Bot(token=TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# ----------------- База данных -----------------
conn = sqlite3.connect("advanced_tasks.db")
cursor = conn.cursor()
cursor.execute('''
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE,
    username TEXT,
    role TEXT DEFAULT 'subordinate'
)
''')
cursor.execute('''
CREATE TABLE IF NOT EXISTS tasks(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    creator_id INTEGER,
    assignee_id INTEGER,
    deadline TEXT,
    status TEXT DEFAULT 'pending',
    created_at TEXT
)
''')
conn.commit()

# ----------------- FSM для добавления задачи -----------------
class TaskStates(StatesGroup):
    waiting_for_assignee = State()
    waiting_for_task_name = State()
    waiting_for_year = State()
    waiting_for_month = State()
    waiting_for_day = State()
    waiting_for_hour = State()
    waiting_for_minute = State()

# ----------------- Старт / меню -----------------
@dp.message_handler(commands=['start'])
async def start_menu(message: types.Message):
    telegram_id = message.from_user.id
    username = message.from_user.username
    # добавляем пользователя в базу, если его нет
    cursor.execute("INSERT OR IGNORE INTO users (telegram_id, username) VALUES (?, ?)", (telegram_id, username))
    conn.commit()
    
    # Получаем роль
    cursor.execute("SELECT role FROM users WHERE telegram_id=?", (telegram_id,))
    role = cursor.fetchone()[0]

    keyboard = types.InlineKeyboardMarkup()
    if role == 'boss':
        keyboard.add(types.InlineKeyboardButton("Добавить задачу", callback_data="add_task"))
        keyboard.add(types.InlineKeyboardButton("Мои задачи", callback_data="my_tasks"))
        keyboard.add(types.InlineKeyboardButton("Подчинённые", callback_data="subordinates"))
    else:
        keyboard.add(types.InlineKeyboardButton("Мои задачи", callback_data="my_tasks"))
    
    await message.answer("Выберите действие:", reply_markup=keyboard)

# ----------------- Callback обработчики -----------------
@dp.callback_query_handler(lambda c: c.data == 'add_task')
async def add_task_cb(callback_query: types.CallbackQuery):
    # Босс выбирает подчинённого
    cursor.execute("SELECT telegram_id, username FROM users WHERE role='subordinate'")
    subs = cursor.fetchall()
    if not subs:
        await bot.send_message(callback_query.from_user.id, "Нет подчинённых для назначения задачи.")
        return
    
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    for sub in subs:
        keyboard.add(types.InlineKeyboardButton(sub[1], callback_data=f"assignee_{sub[0]}"))
    await bot.send_message(callback_query.from_user.id, "Выберите подчинённого для задачи:", reply_markup=keyboard)

@dp.callback_query_handler(lambda c: c.data.startswith("assignee_"))
async def choose_assignee(callback_query: types.CallbackQuery, state: FSMContext):
    assignee_id = int(callback_query.data.split("_")[1])
    await state.update_data(assignee_id=assignee_id)
    await bot.send_message(callback_query.from_user.id, "Введите название задачи:")
    await TaskStates.waiting_for_task_name.set()

# ----------------- FSM шаги -----------------
@dp.message_handler(state=TaskStates.waiting_for_task_name)
async def task_name_step(message: types.Message, state: FSMContext):
    await state.update_data(task_name=message.text)
    # inline кнопки для выбора года
    keyboard = types.InlineKeyboardMarkup(row_width=3)
    now = datetime.datetime.now().year
    for y in range(now, now+5):
        keyboard.add(types.InlineKeyboardButton(str(y), callback_data=f"year_{y}"))
    await message.answer("Выберите год дедлайна:", reply_markup=keyboard)

@dp.callback_query_handler(lambda c: c.data.startswith("year_"), state=TaskStates.waiting_for_task_name)
async def year_step(callback_query: types.CallbackQuery, state: FSMContext):
    year = int(callback_query.data.split("_")[1])
    await state.update_data(year=year)
    # inline кнопки для месяца
    keyboard = types.InlineKeyboardMarkup(row_width=4)
    for m in range(1,13):
        keyboard.add(types.InlineKeyboardButton(str(m), callback_data=f"month_{m}"))
    await bot.send_message(callback_query.from_user.id, "Выберите месяц:", reply_markup=keyboard)
    await TaskStates.waiting_for_year.set()

@dp.callback_query_handler(lambda c: c.data.startswith("month_"), state=TaskStates.waiting_for_year)
async def month_step(callback_query: types.CallbackQuery, state: FSMContext):
    month = int(callback_query.data.split("_")[1])
    await state.update_data(month=month)
    # inline кнопки для дня
    keyboard = types.InlineKeyboardMarkup(row_width=7)
    for d in range(1,32):
        keyboard.add(types.InlineKeyboardButton(str(d), callback_data=f"day_{d}"))
    await bot.send_message(callback_query.from_user.id, "Выберите день:", reply_markup=keyboard)
    await TaskStates.waiting_for_month.set()

@dp.callback_query_handler(lambda c: c.data.startswith("day_"), state=TaskStates.waiting_for_month)
async def day_step(callback_query: types.CallbackQuery, state: FSMContext):
    day = int(callback_query.data.split("_")[1])
    await state.update_data(day=day)
    # inline кнопки для часа
    keyboard = types.InlineKeyboardMarkup(row_width=6)
    for h in range(0,24):
        keyboard.add(types.InlineKeyboardButton(str(h), callback_data=f"hour_{h}"))
    await bot.send_message(callback_query.from_user.id, "Выберите час:", reply_markup=keyboard)
    await TaskStates.waiting_for_day.set()

@dp.callback_query_handler(lambda c: c.data.startswith("hour_"), state=TaskStates.waiting_for_day)
async def hour_step(callback_query: types.CallbackQuery, state: FSMContext):
    hour = int(callback_query.data.split("_")[1])
    await state.update_data(hour=hour)
    # inline кнопки для минут (0,15,30,45)
    keyboard = types.InlineKeyboardMarkup(row_width=4)
    for m in [0,15,30,45]:
        keyboard.add(types.InlineKeyboardButton(str(m), callback_data=f"minute_{m}"))
    await bot.send_message(callback_query.from_user.id, "Выберите минуты:", reply_markup=keyboard)
    await TaskStates.waiting_for_hour.set()

@dp.callback_query_handler(lambda c: c.data.startswith("minute_"), state=TaskStates.waiting_for_hour)
async def minute_step(callback_query: types.CallbackQuery, state: FSMContext):
    minute = int(callback_query.data.split("_")[1])
    data = await state.get_data()
    task_name = data['task_name']
    assignee_id = data['assignee_id']
    year = data['year']
    month = data['month']
    day = data['day']
    hour = data['hour']
    deadline = datetime.datetime(year, month, day, hour, minute)
    deadline_str = deadline.strftime("%Y-%m-%d %H:%M")
    creator_id = callback_query.from_user.id
    created_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    cursor.execute("INSERT INTO tasks (name, creator_id, assignee_id, deadline, created_at) VALUES (?,?,?,?,?)",
                   (task_name, creator_id, assignee_id, deadline_str, created_at))
    conn.commit()
    await bot.send_message(callback_query.from_user.id, f"✅ Задача '{task_name}' создана для подчинённого с дедлайном {deadline_str}")
    await state.finish()

# ----------------- Просмотр своих задач -----------------
@dp.callback_query_handler(lambda c: c.data == 'my_tasks')
async def my_tasks_cb(callback_query: types.CallbackQuery):
    user_id = callback_query.from_user.id
    cursor.execute("SELECT name, deadline, status FROM tasks WHERE assignee_id=?", (user_id,))
    tasks = cursor.fetchall()
    if not tasks:
        await bot.send_message(user_id, "У вас нет задач 😎")
    else:
        msg = "Ваши задачи:\n"
        for idx, t in enumerate(tasks, start=1):
            msg += f"{idx}. {t[0]} | Дедлайн: {t[1]} | Статус: {t[2]}\n"
        await bot.send_message(user_id, msg)

# ----------------- Просмотр подчинённых (только босс) -----------------
@dp.callback_query_handler(lambda c: c.data == 'subordinates')
async def subordinates_cb(callback_query: types.CallbackQuery):
    cursor.execute("SELECT telegram_id, username FROM users WHERE role='subordinate'")
    subs = cursor.fetchall()
    if not subs:
        await bot.send_message(callback_query.from_user.id, "Нет подчинённых 😎")
    else:
        msg = "Список подчинённых:\n"
        for s in subs:
            msg += f"- {s[1]}\n"
        await bot.send_message(callback_query.from_user.id, msg)

# ----------------- Запуск бота -----------------
if __name__ == "__main__":
    executor.start_polling(dp, skip_updates=True)

import asyncio
import logging
import os
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dotenv import load_dotenv

from storage import BASELINE_L100, clear_pending, get_user, update_user, save_message, get_old_messages, remove_message_record

load_dotenv(Path(__file__).parent / ".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=os.environ["BOT_TOKEN"])
dp = Dispatcher()

# --- клавиатуры ---

def main_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⛽ Заправка", callback_data="refuel")],
        [InlineKeyboardButton(text="📊 Мои данные", callback_data="my_data")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")],
    ])


def refuel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📍 Одометр — начало заправки", callback_data="refuel_start")],
        [InlineKeyboardButton(text="✅ Одометр — конец заправки", callback_data="refuel_end")],
        [InlineKeyboardButton(text="⚙️ Базовый расход", callback_data="set_baseline")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")],
    ])


def cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")],
    ])


# --- helpers ---

def parse_odometer(text: str) -> float | None:
    cleaned = text.strip().replace(",", ".").replace(" ", "")
    try:
        value = float(cleaned)
        if value < 0:
            return None
        return value
    except ValueError:
        return None


def parse_liters(text: str) -> float | None:
    return parse_odometer(text)


def fmt(num: float, digits: int = 1) -> str:
    return f"{num:.{digits}f}"


def savings_block(saved_per_100: float, saved_total: float) -> str:
    return (
        f"\n💰 Сэкономлено на 100 км: <b><i>{fmt(saved_per_100, 2)}</i></b> л\n"
        f"💰 Сэкономлено на весь пробег: <b><i>{fmt(saved_total, 2)}</i></b> л"
    )


def calc_stats(liters: float, km: float, baseline: float) -> tuple[float, float, float, float, float]:
    consumption = liters / km * 100
    saved_per_100 = baseline - consumption
    saved_total = baseline * km / 100 - liters
    return consumption, saved_per_100, saved_total


async def cleanup_old_messages() -> None:
    """Фоновая задача для удаления сообщений старше 2 дней"""
    while True:
        try:
            await asyncio.sleep(3600)  # Проверять каждый час
            old_messages = get_old_messages()
            
            for msg_info in old_messages:
                try:
                    await bot.delete_message(
                        chat_id=msg_info["chat_id"],
                        message_id=msg_info["message_id"]
                    )
                    remove_message_record(msg_info["chat_id"], msg_info["message_id"])
                    logger.info(f"Удалено сообщение {msg_info['message_id']} из чата {msg_info['chat_id']}")
                except Exception as e:
                    logger.warning(f"Ошибка при удалении сообщения: {e}")
                    # Удалить запись даже если сообщение не найдено
                    remove_message_record(msg_info["chat_id"], msg_info["message_id"])
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Ошибка в cleanup_old_messages: {e}")


# --- handlers ---

@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    msg = await message.answer(
        "🚗 <b>Учёт расхода дизеля</b>\n\n"
        "Как пользоваться:\n"
        "1️⃣ На заправке — запишите <b>одометр в начале</b>, потом <b>в конце</b> и <b>литры</b>.\n"
        "2️⃣ Бот посчитает расход л/100 км и экономию относительно 12,5 л.\n\n"
        "Выберите действие:",
        reply_markup=main_kb(),
        parse_mode="HTML",
    )
    save_message(message.from_user.id, message.chat.id, msg.message_id)


@dp.message(Command("menu"))
async def cmd_menu(message: Message) -> None:
    await cmd_start(message)


@dp.callback_query(F.data == "back_main")
@dp.callback_query(F.data == "cancel")
async def on_cancel(query: CallbackQuery) -> None:
    clear_pending(query.from_user.id)
    await query.message.edit_text(
        "Главное меню. Выберите действие:",
        reply_markup=main_kb(),
    )
    save_message(query.from_user.id, query.message.chat.id, query.message.message_id)
    await query.answer()


@dp.callback_query(F.data == "my_data")
async def on_my_data(query: CallbackQuery) -> None:
    user = get_user(query.from_user.id)
    start = user["refuel_start_odometer"]
    last = user["last_refuel_odometer"]
    liters = user["last_liters"]
    cons = user["last_consumption_l100"]
    trip_km = user.get("last_trip_km")
    baseline = user.get("baseline_l100", BASELINE_L100)

    text = "📊 <b>Ваши данные</b>\n\n"
    text += f"Одометр начала: <b>{fmt(start) if start else '—'}</b> км\n"
    text += f"Одометр конца: <b>{fmt(last) if last else '—'}</b> км\n"
    if trip_km:
        text += f"Пробег: <b>{fmt(trip_km)}</b> км\n"
    text += f"Залито: <b>{fmt(liters, 2) if liters else '—'}</b> л\n"
    text += f"Расход: <b>{fmt(cons) if cons else '—'}</b> л/100 км\n"
    text += f"Базовый расход: <b>{fmt(baseline)}</b> л/100 км"
    if cons is not None and trip_km and liters:
        _, saved_per_100, saved_total = calc_stats(liters, trip_km, baseline)
        text += savings_block(saved_per_100, saved_total)

    await query.message.edit_text(text, reply_markup=main_kb(), parse_mode="HTML")
    save_message(query.from_user.id, query.message.chat.id, query.message.message_id)
    await query.answer()


@dp.callback_query(F.data == "refuel")
async def on_refuel_menu(query: CallbackQuery) -> None:
    user = get_user(query.from_user.id)
    hint = ""
    if user["refuel_start_odometer"] is None:
        hint = "\n\n⚠️ Сначала запишите одометр <b>в начале</b> заправки."
    elif user["last_refuel_odometer"] is None:
        hint = f"\n\n✅ Начало записано: <b>{fmt(user['refuel_start_odometer'])}</b> км.\nТеперь запишите конец и литры."
    baseline = user.get("baseline_l100", BASELINE_L100)
    hint += f"\n\nБазовый расход для расчёта экономии: <b>{fmt(baseline)}</b> л/100 км.\nЧтобы изменить — нажмите "
    
    await query.message.edit_text(
        f"⛽ <b>Заправка</b>{hint}",
        reply_markup=refuel_kb(),
        parse_mode="HTML",
    )
    save_message(query.from_user.id, query.message.chat.id, query.message.message_id)
    await query.answer()


@dp.callback_query(F.data == "set_baseline")
async def on_set_baseline(query: CallbackQuery) -> None:
    update_user(query.from_user.id, pending_action="set_baseline")
    user = get_user(query.from_user.id)
    current = user.get("baseline_l100", BASELINE_L100)
    await query.message.edit_text(
        f"⚙️ Текущий базовый расход: <b>{fmt(current)}</b> л/100 км\n\n"
        "Введите новый базовый расход (л/100 км), например: 12.5",
        reply_markup=cancel_kb(),
        parse_mode="HTML",
    )
    save_message(query.from_user.id, query.message.chat.id, query.message.message_id)
    await query.answer()


@dp.callback_query(F.data == "refuel_start")
async def on_refuel_start(query: CallbackQuery) -> None:
    update_user(query.from_user.id, pending_action="refuel_start")
    await query.message.edit_text(
        "📍 Введите <b>одометр в начале заправки</b> (км):",
        reply_markup=cancel_kb(),
        parse_mode="HTML",
    )
    save_message(query.from_user.id, query.message.chat.id, query.message.message_id)
    await query.answer()


@dp.callback_query(F.data == "refuel_end")
async def on_refuel_end(query: CallbackQuery) -> None:
    user = get_user(query.from_user.id)
    if user["refuel_start_odometer"] is None:
        await query.answer("Сначала запишите одометр в начале заправки!", show_alert=True)
        return

    update_user(query.from_user.id, pending_action="refuel_end_odometer")
    await query.message.edit_text(
        f"✅ Начало: <b>{fmt(user['refuel_start_odometer'])}</b> км\n\n"
        "Введите <b>одометр в конце заправки</b> (км):",
        reply_markup=cancel_kb(),
        parse_mode="HTML",
    )
    save_message(query.from_user.id, query.message.chat.id, query.message.message_id)
    await query.answer()


@dp.message(F.text)
async def on_text(message: Message) -> None:
    user = get_user(message.from_user.id)
    action = user.get("pending_action")
    if not action:
        msg = await message.answer("Выберите действие в меню:", reply_markup=main_kb())
        save_message(message.from_user.id, message.chat.id, msg.message_id)
        return

    if action == "set_baseline":
        val = parse_liters(message.text)
        if val is None or val <= 0:
            msg = await message.answer("Введите корректное число литров на 100 км. Например: 12.5")
            save_message(message.from_user.id, message.chat.id, msg.message_id)
            return

        update_user(message.from_user.id, baseline_l100=val, pending_action=None)
        msg = await message.answer(
            f"⚙️ Базовый расход установлен: <b>{fmt(val)}</b> л/100 км",
            reply_markup=main_kb(),
            parse_mode="HTML",
        )
        save_message(message.from_user.id, message.chat.id, msg.message_id)
        return

    if action == "refuel_start":
        odometer = parse_odometer(message.text)
        if odometer is None:
            msg = await message.answer("Введите число — пробег в км. Например: 125430")
            save_message(message.from_user.id, message.chat.id, msg.message_id)
            return

        update_user(
            message.from_user.id,
            refuel_start_odometer=odometer,
            pending_action=None,
        )
        msg = await message.answer(
            f"📍 Начало заправки: <b>{fmt(odometer)}</b> км\n\n"
            "Теперь после заправки нажмите «Одометр — конец заправки».",
            reply_markup=refuel_kb(),
            parse_mode="HTML",
        )
        save_message(message.from_user.id, message.chat.id, msg.message_id)
        return

    if action == "refuel_end_odometer":
        odometer = parse_odometer(message.text)
        if odometer is None:
            msg = await message.answer("Введите число — пробег в км.")
            save_message(message.from_user.id, message.chat.id, msg.message_id)
            return

        start = user["refuel_start_odometer"]
        if odometer < start:
            msg = await message.answer(
                f"Одометр в конце ({fmt(odometer)}) не может быть меньше начала ({fmt(start)})."
            )
            save_message(message.from_user.id, message.chat.id, msg.message_id)
            return

        update_user(
            message.from_user.id,
            pending_action="refuel_end_liters",
            end_odometer_temp=odometer,
        )

        msg = await message.answer(
            f"✅ Конец заправки: <b>{fmt(odometer)}</b> км\n\n"
            "Сколько <b>литров</b> залили?",
            reply_markup=cancel_kb(),
            parse_mode="HTML",
        )
        save_message(message.from_user.id, message.chat.id, msg.message_id)
        return

    if action == "refuel_end_liters":
        liters = parse_liters(message.text)
        if liters is None or liters <= 0:
            msg = await message.answer("Введите количество литров. Например: 45.5")
            save_message(message.from_user.id, message.chat.id, msg.message_id)
            return

        start = user["refuel_start_odometer"]
        end = user.get("end_odometer_temp") or user["last_refuel_odometer"]
        km = end - start

        if km <= 0:
            msg = await message.answer(
                "Пробег должен быть больше 0 км. Проверьте одометры: "
                "конец должен быть больше начала."
            )
            save_message(message.from_user.id, message.chat.id, msg.message_id)
            return

        baseline = user.get("baseline_l100", BASELINE_L100)
        consumption, saved_per_100, saved_total = calc_stats(liters, km, baseline)

        update_user(
            message.from_user.id,
            last_refuel_odometer=end,
            last_liters=liters,
            last_consumption_l100=consumption,
            last_trip_km=km,
            refuel_start_odometer=start,
            pending_action=None,
            end_odometer_temp=None,
        )

        text = (
            f"⛽ <b>Заправка завершена</b>\n\n"
            f"📍 Начало: <b>{fmt(start)}</b> км\n"
            f"✅ Конец: <b>{fmt(end)}</b> км\n"
            f"⛽ Залито: <b>{fmt(liters, 2)}</b> л\n"
            f"\n📏 Пробег: <b>{fmt(km)}</b> км\n"
            f"📊 Расход: <b>{fmt(consumption)}</b> л/100 км\n"
            f"📉 База: {fmt(baseline)} л/100 км"
            f"{savings_block(saved_per_100, saved_total)}"
        )

        msg = await message.answer(text, reply_markup=main_kb(), parse_mode="HTML")
        save_message(message.from_user.id, message.chat.id, msg.message_id)
        return


async def main() -> None:
    logger.info("Бот запущен")
    # Запустить фоновую задачу для очистки старых сообщений
    cleanup_task = asyncio.create_task(cleanup_old_messages())
    try:
        await dp.start_polling(bot)
    except asyncio.CancelledError:
        pass
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass


if __name__ == "__main__":
    asyncio.run(main())

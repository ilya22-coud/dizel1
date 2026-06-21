import json
import time
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data.json"
BASELINE_L100 = 12.5
MESSAGE_LIFETIME = 2 * 24 * 3600  # 2 дня в секундах


def _load() -> dict:
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return {}


def _save(data: dict) -> None:
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_user(user_id: int) -> dict:
    data = _load()
    uid = str(user_id)
    if uid not in data:
        data[uid] = {
            "refuel_start_odometer": None,
            "last_refuel_odometer": None,
            "last_liters": None,
            "last_consumption_l100": None,
            "last_trip_km": None,
            "end_odometer_temp": None,
            "pending_action": None,
            "baseline_l100": BASELINE_L100,
        }
        _save(data)
    return data[uid]


def update_user(user_id: int, **fields) -> dict:
    data = _load()
    uid = str(user_id)
    user = get_user(user_id)
    user.update(fields)
    data[uid] = user
    _save(data)
    return user


def clear_pending(user_id: int) -> None:
    update_user(user_id, pending_action=None)


def save_message(user_id: int, chat_id: int, message_id: int) -> None:
    """Сохранить ID сообщения с временем отправки"""
    data = _load()
    uid = str(user_id)
    if "messages" not in data:
        data["messages"] = {}
    
    msg_key = f"{chat_id}_{message_id}"
    data["messages"][msg_key] = {
        "user_id": user_id,
        "chat_id": chat_id,
        "message_id": message_id,
        "timestamp": time.time(),
    }
    _save(data)


def get_old_messages(before_seconds: int = MESSAGE_LIFETIME) -> list:
    """Получить список сообщений, старше чем before_seconds"""
    data = _load()
    messages = data.get("messages", {})
    current_time = time.time()
    old = []
    
    for msg_key, msg_info in messages.items():
        if current_time - msg_info["timestamp"] > before_seconds:
            old.append(msg_info)
    
    return old


def remove_message_record(chat_id: int, message_id: int) -> None:
    """Удалить запись о сообщении из хранилища"""
    data = _load()
    msg_key = f"{chat_id}_{message_id}"
    if "messages" in data and msg_key in data["messages"]:
        del data["messages"][msg_key]
        _save(data)

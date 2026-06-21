# 🚀 Деплой на Railway

## Быстрый старт (5 минут)

### 1. Подготовка на локальной машине
```bash
# Убедитесь, что у вас есть все файлы в папке:
# - bot.py
# - storage.py
# - requirements.txt
# - Procfile
# - runtime.txt
# - .env.example (с примером переменных окружения)
# - .gitignore
```

### 2. Инициализация Git репозитория
```bash
cd "путь/к/дизель"
git init
git add .
git commit -m "Initial commit"
```

### 3. Регистрация и деплой на Railway

1. Перейдите на [railway.app](https://railway.app)
2. Зарегистрируйтесь (GitHub, Google или по почте)
3. Нажмите **New Project** → **Deploy from GitHub**
4. Авторизуйте GitHub и выберите репозиторий `dizel`
5. Railway автоматически:
   - Установит зависимости из `requirements.txt`
   - Запустит команду из `Procfile` (worker: python bot.py)
   - Определит версию Python из `runtime.txt`

### 4. Установка переменных окружения
1. В Railway projekta перейдите на вкладку **Variables**
2. Добавьте:
   ```
   BOT_TOKEN=ваш_токен_бота_из_@BotFather
   ```
3. Нажмите **Deploy**

### 5. Проверка статуса
- В вкладке **Build** должен быть статус ✅ **Success**
- Бот будет работать 24/7 на серверах Railway

---

## Альтернативы

### Fly.io (аналогично Railway)
- Перейдите на [fly.io](https://fly.io)
- `flyctl launch` → выберите Python
- `flyctl deploy`
- Установите переменные: `flyctl secrets set BOT_TOKEN=xxx`

### Что происходит
- Бот запускается командой `python bot.py`
- Использует **polling** (постоянное подключение к Telegram)
- Сообщения автоматически удаляются через 2 дня
- `data.json` хранится локально (при рестарте контейнера обнулится!)

---

## ⚠️ Важно: Хранилище данных

Сейчас используется локальный `data.json`. При деплое на Railway:
- Данные сохраняются во время работы
- **При рестарте контейнера данные теряются!**

Для сохранения между рестартами предлагаю:

### Опция 1: MongoDB Atlas (бесплатно до 512 МБ)
Добавить в `bot.py`:
```python
from pymongo import MongoClient
client = MongoClient(os.environ["MONGO_URI"])
# Замените save_message() на MongoDB
```

### Опция 2: Railway Postgres (включен в бесплатный план)
Использовать SQL базу вместо JSON файла.

### Опция 3: Оставить как есть
Если потеря данных некритична между рестартами (обычно рестартов 1-2 в неделю).

---

## Команды для локального тестирования перед деплоем

```bash
# Проверить синтаксис
python -m py_compile bot.py storage.py

# Запустить локально
python bot.py

# Проверить, что .env загружается правильно
python -c "from dotenv import load_dotenv; import os; load_dotenv(); print(os.getenv('BOT_TOKEN')[:10]+'***')"
```

Всё готово — просто запушьте на GitHub и Railway сам все остальное сделает! 🚀

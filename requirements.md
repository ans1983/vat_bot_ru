Техническое задание: Telegram-бот расчёта НДС
1. Общие сведения
ПолеЗначениеНазваниеVAT Calculator BotЯзык реализацииPython 3.11Среда выполненияDocker (python:3.11-slim)АрхитектураMonolith — вся логика в одном файле main.pyЛицензиитолько open-source (MIT / Apache 2.0)

2. Функциональные требования
Бот получает от пользователя числовую сумму и возвращает структурированный ответ:
Блок 1 — введённая сумма

сама сумма (2 знака после запятой)
сумма прописью на русском языке

Блок 2 — с НДС 22%

сумма × 1.22 — итог с НДС
сумма × 0.22 — размер НДС
оба значения прописью

Блок 3 — без НДС 22%

сумма / 1.22 — база без НДС (округление: ROUND_HALF_UP, 2 знака)
сумма − база — размер НДС
оба значения прописью

Команды: /start, /help — приветствие + инструкция.

3. Структура проекта
vat_bot/
├── main.py              # единственный файл с бизнес-логикой
├── requirements.txt     # зависимости pip
├── Dockerfile           # сборка образа
├── .env.example         # шаблон переменных окружения
└── README.md

4. Зависимости (requirements.txt)
python-telegram-bot==20.7
num2words==0.5.13
Только open-source библиотеки. python-telegram-bot — лицензия LGPLv3, num2words — лицензия LGPL.

5. Архитектура main.py
Файл делится на четыре логических раздела:
Раздел A — конфигурация
pythonTOKEN = "YOUR_TELEGRAM_BOT_TOKEN_HERE"  # вписать токен сюда
VAT_RATE = Decimal("0.22")
Раздел B — вычислительное ядро
pythondef calculate_vat(amount: Decimal) -> dict:
    """
    Возвращает словарь:
      original, original_words,
      with_vat, vat_amount, with_vat_words, vat_amount_words,
      without_vat, vat_from_amount, without_vat_words, vat_from_amount_words
    """
Все арифметические операции — через decimal.Decimal с ROUND_HALF_UP, чтобы исключить ошибки плавающей точки.
Раздел C — конвертация числа в текст
pythondef amount_to_words(amount: Decimal) -> str:
    """
    Конвертирует сумму в строку вида:
    'Одна тысяча рублей 00 копеек'
    Использует num2words(n, lang='ru', to='currency')
    """
Раздел D — хэндлеры Telegram и точка входа
pythonasync def start_handler(update, context): ...
async def help_handler(update, context): ...
async def message_handler(update, context):
    # парсинг → calculate_vat() → format_response() → reply
    ...

def format_response(data: dict) -> str:
    """Собирает итоговый текст ответа"""

if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).build()
    # регистрация хэндлеров
    app.run_polling()

6. Пример ответа бота (точный формат)
Введённая сумма: 1000.00
Одна тысяча рублей 00 копеек
_________
С НДС 22%: 1220.00
Прописью: Одна тысяча двести двадцать рублей 00 копеек
Сумма НДС 22%: 220.00
Прописью: Двести двадцать рублей 00 копеек
_________
Без НДС 22%: 819.67
Прописью: Восемьсот девятнадцать рублей 67 копеек
Сумма НДС 22%: 180.33
Прописью: Сто восемьдесят рублей 33 копейки

7. Обработка ошибок
СитуацияОтвет ботаВведён не числовой текст«Пожалуйста, введите числовую сумму. Пример: 1000 или 1500.50»Отрицательное число«Сумма должна быть положительной»Число > 10^15«Сумма слишком большая для расчёта»Нулевое значение«Сумма должна быть больше нуля»

8. Dockerfile
dockerfileFROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

CMD ["python", "main.py"]
Все ресурсы — в одном контейнере. Никаких внешних томов, баз данных и сетевых зависимостей кроме Telegram API.

9. Сборка и запуск
bash# 1. Сборка образа
docker build -t vat-bot .

# 2. Запуск (токен вписан в main.py)
docker run -d --restart=unless-stopped --name vat-bot vat-bot

# 3. Просмотр логов
docker logs -f vat-bot

10. Нефункциональные требования

Все вычисления — decimal.Decimal, без float
Округление — ROUND_HALF_UP (бухгалтерский стандарт)
Бот работает в режиме long-polling (без webhook)
Образ не требует интернета во время работы кроме доступа к api.telegram.org
Логирование — стандартный logging Python в stdout


11. Критерии приёмки

 Команды /start и /help возвращают подсказку
 Сумма 1000 даёт точный результат из примера выше
 Сумма 1500.75 корректно считается и выводится прописью
 Нечисловой ввод обрабатывается без краша бота
 Docker-образ собирается командой docker build без ошибок
 Бот стартует и отвечает на сообщения после docker run

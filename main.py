import logging
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ─────────────────────────────────────────────
# КОНФИГУРАЦИЯ
# ─────────────────────────────────────────────
TOKEN = "?????"
VAT_RATE = Decimal("0.22")
MAX_AMOUNT = Decimal("999999999999999")

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# КОНВЕРТАЦИЯ ЧИСЛА ПРОПИСЬЮ
# Встроенная реализация — без внешних зависимостей.
# Поддерживает суммы до 999 999 999 999 999.
# ─────────────────────────────────────────────
_ONES = ["", "один", "два", "три", "четыре",
         "пять", "шесть", "семь", "восемь", "девять"]
_ONES_F = ["", "одна", "две", "три", "четыре",
           "пять", "шесть", "семь", "восемь", "девять"]
_TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать",
          "четырнадцать", "пятнадцать", "шестнадцать",
          "семнадцать", "восемнадцать", "девятнадцать"]
_TENS = ["", "десять", "двадцать", "тридцать", "сорок",
         "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
_HUNDREDS = ["", "сто", "двести", "триста", "четыреста",
             "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот"]


def _inflect(n: int, f1: str, f2: str, f5: str) -> str:
    """Возвращает правильную форму слова по числу n."""
    n = abs(n) % 100
    if 11 <= n <= 19:
        return f5
    n = n % 10
    if n == 1:
        return f1
    if 2 <= n <= 4:
        return f2
    return f5


def _three_digits(n: int, feminine: bool = False) -> list:
    """Переводит число 0–999 в список слов. feminine=True для тысяч."""
    parts = []
    h, r = divmod(n, 100)
    if h:
        parts.append(_HUNDREDS[h])
    if 10 <= r <= 19:
        parts.append(_TEENS[r - 10])
    else:
        t, o = divmod(r, 10)
        if t:
            parts.append(_TENS[t])
        if o:
            parts.append((_ONES_F if feminine else _ONES)[o])
    return parts


def _integer_to_words(n: int) -> str:
    """Переводит целое неотрицательное число в русские слова."""
    if n == 0:
        return "ноль"
    parts = []
    billions = n // 1_000_000_000
    millions = (n % 1_000_000_000) // 1_000_000
    thousands = (n % 1_000_000) // 1_000
    rest = n % 1_000

    if billions:
        parts += _three_digits(billions)
        parts.append(_inflect(billions, "миллиард", "миллиарда", "миллиардов"))
    if millions:
        parts += _three_digits(millions)
        parts.append(_inflect(millions, "миллион", "миллиона", "миллионов"))
    if thousands:
        parts += _three_digits(thousands, feminine=True)
        parts.append(_inflect(thousands, "тысяча", "тысячи", "тысяч"))
    if rest:
        parts += _three_digits(rest)

    return " ".join(parts)


def amount_to_words(amount: Decimal) -> str:
    """
    Конвертирует Decimal-сумму в строку вида:
    'Одна тысяча рублей 00 копеек'
    """
    rubles = int(amount)
    kopecks = int(round((amount - Decimal(rubles)) * 100))

    rub_words = _integer_to_words(rubles)
    rub_lbl = _inflect(rubles, "рубль", "рубля", "рублей")
    kop_lbl = _inflect(kopecks, "копейка", "копейки", "копеек")

    result = f"{rub_words} {rub_lbl} {kopecks:02d} {kop_lbl}"
    return result[0].upper() + result[1:]


# ─────────────────────────────────────────────
# ВЫЧИСЛИТЕЛЬНОЕ ЯДРО
# ─────────────────────────────────────────────
def calculate_vat(amount: Decimal) -> dict:
    """
    Принимает сумму (Decimal) и возвращает словарь:
      original        — введённая сумма
      with_vat        — сумма с НДС (amount × 1.22)
      vat_amount      — размер НДС сверху (amount × 0.22)
      without_vat     — база без НДС (amount / 1.22)
      vat_from_amount — НДС, выделенный из суммы (amount − without_vat)
    Все вычисления через Decimal с ROUND_HALF_UP.
    """
    two = Decimal("0.01")

    original = amount.quantize(two, ROUND_HALF_UP)
    vat_amount = (amount * VAT_RATE).quantize(two, ROUND_HALF_UP)
    with_vat = (amount + vat_amount).quantize(two, ROUND_HALF_UP)
    without_vat = (amount / (Decimal("1") + VAT_RATE)).quantize(two, ROUND_HALF_UP)
    vat_from_amount = (amount - without_vat).quantize(two, ROUND_HALF_UP)

    return {
        "original": original,
        "with_vat": with_vat,
        "vat_amount": vat_amount,
        "without_vat": without_vat,
        "vat_from_amount": vat_from_amount,
    }


# ─────────────────────────────────────────────
# ФОРМАТИРОВАНИЕ ОТВЕТА
# ─────────────────────────────────────────────
def format_response(data: dict) -> str:
    """Собирает итоговую строку ответа по шаблону из ТЗ."""
    sep = "_________"
    lines = [
        f"Введённая сумма: {data['original']:.2f}",
        amount_to_words(data["original"]),
        sep,
        f"С НДС 22%: {data['with_vat']:.2f}",
        f"Прописью: {amount_to_words(data['with_vat'])}",
        f"Сумма НДС 22%: {data['vat_amount']:.2f}",
        f"Прописью: {amount_to_words(data['vat_amount'])}",
        sep,
        f"Без НДС 22%: {data['without_vat']:.2f}",
        f"Прописью: {amount_to_words(data['without_vat'])}",
        f"Сумма НДС 22%: {data['vat_from_amount']:.2f}",
        f"Прописью: {amount_to_words(data['vat_from_amount'])}",
    ]
    return "\n".join(lines)


def parse_amount(text: str):
    """
    Парсит введённый пользователем текст в Decimal.
    Принимает: 1000 / 1000.50 / 1 000.50 / 1,000.50 / 1000,50
    Возвращает None при невалидном вводе.
    """
    text = text.strip().replace(" ", "").replace("\u00a0", "")

    # Запятая как десятичный разделитель (европейский формат: 1000,50)
    if text.count(",") == 1 and "." not in text:
        before, after = text.split(",")
        if len(after) <= 2:
            text = before + "." + after
        else:
            text = text.replace(",", "")
    else:
        text = text.replace(",", "")

    try:
        return Decimal(text)
    except InvalidOperation:
        return None


# ─────────────────────────────────────────────
# TELEGRAM ХЭНДЛЕРЫ
# ─────────────────────────────────────────────
HELP_TEXT = (
    "💰 *VAT Calculator Bot* — расчёт НДС 22%\n\n"
    "Введите сумму, и я покажу:\n"
    "• сумму с НДС 22%\n"
    "• сумму без НДС 22%\n"
    "• все суммы прописью на русском\n\n"
    "Примеры ввода:\n"
    "`1000`\n"
    "`1500.75`\n"
    "`250 000`\n"
    "`1,500.50`"
)


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    name = update.effective_user.first_name
    await update.message.reply_text(
        f"Привет, {name}! 👋\n\n" + HELP_TEXT,
        parse_mode="Markdown",
    )


async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT, parse_mode="Markdown")


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_text = update.message.text.strip()
    logger.info("User %s sent: %s", update.effective_user.id, user_text)

    amount = parse_amount(user_text)

    if amount is None:
        await update.message.reply_text(
            "⚠️ Не удалось распознать сумму.\n"
            "Пожалуйста, введите числовую сумму.\n"
            "Пример: `1000` или `1500.50`",
            parse_mode="Markdown",
        )
        return

    if amount <= Decimal("0"):
        await update.message.reply_text("⚠️ Сумма должна быть больше нуля.")
        return

    if amount > MAX_AMOUNT:
        await update.message.reply_text("⚠️ Сумма слишком большая для расчёта.")
        return

    data = calculate_vat(amount)
    response = format_response(data)

    await update.message.reply_text(response)
    logger.info("Replied to user %s", update.effective_user.id)


# ─────────────────────────────────────────────
# ТОЧКА ВХОДА
# ─────────────────────────────────────────────
def main() -> None:
    logger.info("Starting VAT Calculator Bot...")
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("help", help_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    logger.info("Bot is running. Press Ctrl+C to stop.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()

FROM python:3.11-slim

# Метаданные
LABEL maintainer="VAT Bot"
LABEL description="Telegram bot for VAT 22% calculation"

WORKDIR /app

# Копируем зависимости отдельно — используем кэш слоёв Docker
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Копируем единственный файл с логикой
COPY main.py .

# Запуск
CMD ["python", "-u", "main.py"]

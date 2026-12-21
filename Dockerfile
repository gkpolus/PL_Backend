#FROM python:3.13
#WORKDIR /app
#COPY . /app
#
#
#
#
#
#
#
##RUN pip install --upgrade pip setuptools
#RUN pip install --no-cache-dir --index-url https://mirror.sjtu.edu.cn/pypi/web/simple -r setup.txt
#RUN python manage.py migrate
#RUN python manage.py collectstatic --noinput
#EXPOSE 8000
#CMD ["sh", "-c", "python manage.py collectstatic --noinput && uvicorn settings.asgi:application --host 127.0.0.1 --port 8000 --reload"]

# Используем официальный образ Python
FROM python:3.13
# Устанавливаем рабочую директорию
WORKDIR /app
# pg_dump 18: сервер PostgreSQL 18, клиент из Debian 17 снимать дамп отказывается
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc --fail https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && . /etc/os-release \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main" > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-18 \
    && rm -rf /var/lib/apt/lists/*
# Копируем файлы проекта в контейнер
COPY . /app/
# Обновляем pip и устанавливаем setuptools
RUN pip install --upgrade pip setuptools
# Устанавливаем зависимости
RUN pip install --no-cache-dir -r setup.txt
# MCP SDK тянет PyJWT>=2.10, simplejwt в setup.txt зафиксирован на PyJWT<2.10.
# Второй шаг ставит gateway и обновляет PyJWT; simplejwt 5.5 с PyJWT 2.15 импортируется.
RUN pip install --no-cache-dir "mcp==1.30.0"
# Выполняем команду collectstatic
RUN python manage.py collectstatic --noinput
# Применяем миграции
RUN python manage.py migrate
# Открываем порт, на котором будет работать приложение
EXPOSE 8000
# Команда для запуска приложения с Uvicorn
CMD ["sh", "-c", "python manage.py collectstatic --noinput && uvicorn settings.asgi:application --host 0.0.0.0 --port 8000 --reload"]
#ENTRYPOINT ./ent_point.sh
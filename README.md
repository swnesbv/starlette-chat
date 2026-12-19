# starlette(auth, chat, sitemap)

Требуется Python >= 3.11 (starlette 1.10 / SQLAlchemy 2.1).

    python3.12 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env   # заполните SECRET, пароль БД и почту
    createdb chat
    python main.py         # таблицы и демо-данные создаются в lifespan

Запускать из корня проекта (пути ./templates и ./static относительные).
Демо-пользователи: one@example.com (admin, privileged), two@example.com (privileged),
three@example.com, four@example.com — пароль у всех: password (только для демо!).
Sitemap: /sitemap/generate-sitemap (только для авторизованных).
# starlette(auth, chat, sitemap)

python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in SECRET, DB password, and email
# create the database: createdb chat
python main.py
# tables and seed data will be created via lifespan
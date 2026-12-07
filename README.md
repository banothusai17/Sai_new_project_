# PyQuest – Gamified Python Learning Platform (Flask)

## Run locally
```
pip install -r requirements.txt
python app.py
```

## Deploy on Vercel
1. Push this folder to the ROOT of a GitHub repo (app.py must be at the top level, not inside another folder). Vercel auto-detects Flask.
2. In Vercel → Project → Settings → Environment Variables add:
   - `SECRET_KEY`  – any long random string
   - `DATABASE_URL` – a hosted Postgres URL (Neon / Vercel Postgres / Supabase)
3. Deploy. Tables and the 4 sample lessons are created automatically on first request.

Without `DATABASE_URL` the app falls back to SQLite in `/tmp`, which Vercel wipes
on cold starts (accounts will disappear) – fine for a quick demo only.

# ClosetMuse Python Backend

This backend provides account authentication, private clothing storage, saved preferences,
outfit generation and wear history for the ClosetMuse website.

## Windows setup

```powershell
cd C:\Users\karti\outfit\closetmuse\server
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
py -3.12 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the generated value after `SECRET_KEY=` in `.env`. The project refuses to start
without a key of at least 32 characters outside test mode.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Open <http://127.0.0.1:8000/docs>.

## macOS or Linux

```bash
cd /path/to/closetmuse/server
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

## Test commands

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\ruff.exe check app tests scripts
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts\smoke_test.py
```

## Docker

The image uses a non-root user and stores persistent files in Docker volumes.

```powershell
docker build -t closetmuse-api .
docker run --rm -p 8000:8000 `
  -e APP_ENV=production `
  -e SECRET_KEY="replace-with-at-least-32-random-characters" `
  -v closetmuse-data:/app/data `
  -v closetmuse-storage:/app/storage `
  closetmuse-api
```

The container runs `alembic upgrade head` before starting Uvicorn.

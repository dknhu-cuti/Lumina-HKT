# Thấu Cảm — Backend

## Yêu cầu
- Python 3.11+
- PostgreSQL 15+

## Cài đặt

```bash
# 1. Tạo virtual environment
cd backend
python -m venv venv

# 2. Kích hoạt venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# 3. Cài dependencies
pip install -r requirements.txt

# 4. Tạo .env từ template
copy .env.example .env
# → Mở .env, điền FPT_AI_API_KEY và DATABASE_URL

# 5. Tạo database
psql -U postgres -c "CREATE DATABASE thaucam_db;"
psql -U postgres -d thaucam_db -f db/migrations.sql

# 6. Chạy server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## Endpoints
- `GET  /health` — Health check
- `POST /auth/signup` — Tạo player mới
- `POST /auth/signin` — Đăng nhập
- `POST /session/start` — Bắt đầu phiên chơi
- `POST /chat` — Chat (non-streaming)
- `POST /chat/stream` — Chat SSE streaming
- `GET  /player/{id}/profile` — Lấy profile
- `GET  /centers` — Danh sách trung tâm tư vấn

## API Docs
Truy cập `http://localhost:8000/docs` sau khi chạy server.

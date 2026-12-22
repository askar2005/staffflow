# StaffFlow — Phase 1 Local Setup & Verification Guide

## 1. Prerequisites
- Python 3.11+ (`backend/venv` already provisioned)
- Node.js 20+ and npm (`frontend/node_modules` installed)
- PostgreSQL 15+ running on `localhost:5432` with database `staffflow_db`

## 2. Backend Configuration (`backend/.env`)
Ensure `backend/.env` contains valid PostgreSQL credentials (percent-encode special characters like `@` as `%40` in passwords):

```env
DATABASE_URL=postgresql+psycopg://postgres:<encoded_password>@localhost:5432/staffflow_db
SECRET_KEY=<strong-random-secret>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
FRONTEND_URL=http://localhost:5173
```

## 3. Run Database Migrations
```powershell
cd backend
.\venv\Scripts\alembic.exe upgrade head
```

## 4. Provision Initial HOD Account
Public HOD registration is disabled. Create the initial HOD account using the CLI:

```powershell
cd backend
.\venv\Scripts\python.exe -m scripts.setup_hod --email hod@university.edu --full-name "Dr. Meera Nair"
```

## 5. Start Backend & Frontend Servers
Backend API (`http://localhost:8000`, OpenAPI docs at `http://localhost:8000/docs`):
```powershell
cd backend
.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

Frontend App (`http://localhost:5173`):
```powershell
cd frontend
npm run dev
```

## 6. Run Tests & Checks
Backend unit & integration suite:
```powershell
cd backend
.\venv\Scripts\pytest.exe -v
```

Frontend typecheck, lint & production build:
```powershell
cd frontend
npm run build
npm run lint
```

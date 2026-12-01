# DHARA

Carbon intelligence and carbon-neutrality planning for Indian coal mines. DHARA records mine-owned activity data, applies visible configurable emission factors, calculates CO2e, compares planning scenarios, and creates a transparent roadmap.

## Run locally

Frontend and backend are deliberately separated:

```text
frontend/       Static DHARA client (HTML, CSS, JavaScript)
backend/        FastAPI, SQLAlchemy models, tests, and seed command
```

Run the frontend from its folder and API separately:

```bash
cd frontend
python -m http.server 5173
```

API:

```bash
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/uvicorn app.main:app --reload
```

The API uses SQLite locally by default (`dhara.db`) and switches to PostgreSQL when `DATABASE_URL` is supplied. Copy `.env.example` and change `SECRET_KEY` for a deployment.

## Deploy to Render

`render.yaml` defines the frontend, API, and PostgreSQL services. Push this repository to GitHub, then in Render choose **New + → Blueprint**, select the repository, and apply the blueprint. The frontend is served at `https://dhara-frontend.onrender.com`; the API health check is at `/health`. New users create their own account in the app; no shared demo login is provisioned.

This blueprint uses Render's free plans for a demo. Free PostgreSQL databases are temporary and can expire, and free web services may sleep. Do not use this profile for production mine or user data. For production, select a persistent paid database plan and update `CORS_ORIGINS` if you use a custom frontend domain.

## API highlights

`POST /auth/register`, `POST /auth/login`, `GET|POST /mines`, `POST|GET /activities`, `GET /emissions/summary`, `POST /carbon-sinks`, `GET /carbon-gap`, `POST /scenarios`, `POST|GET /roadmaps`, and `POST /reports` are available. `GET /reports/{id}/pdf` downloads a generated PDF assessment. Administrators can manage configurable factors through `GET|POST|PUT /admin/emission-factors`.

All emissions use `activity value × factor / 1000` to produce tCO2e. Demonstration factors are explicitly labelled and are not government or mine data.

## Containers

`docker compose up --build` starts the frontend at `http://localhost:5173`, FastAPI at `http://localhost:8000`, and PostgreSQL. Set a secure `SECRET_KEY` before using this outside a demo.

Seed transparent demonstration factors with `python -m app.seed` from the `backend` directory. They are deliberately labelled demonstration values and should be replaced with the reporting methodology approved for a real mine.

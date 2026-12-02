# ORBIT AI

ORBIT AI is a role-protected business operations application for managing products, inventory, customers, suppliers, sales and purchase orders, reports, and CSV exports. It also includes an optional Gemini-powered assistant with a fixed, read-only business-data tool allowlist.

## Architecture

- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Alembic, and JWT authentication.
- **Database:** SQLite for local development; PostgreSQL is supported when its driver and database are configured.
- **Frontend:** React, React Router, Vite, Tailwind CSS, and Axios.
- **Assistant:** Gemini API integration is optional. The application does not need a Gemini key for its business workflows.

## Repository layout

```text
backend/
  alembic/             Database migration environment and revisions
  app/
    agents/             Gemini provider and read-only assistant tools
    api/                Authentication, business, report, and assistant routes
    core/               Configuration, security, and shared exceptions
    db/                 SQLAlchemy engine and session configuration
    models/              ORM models
    schemas/             Request and response schemas
    services/            Business rules and database operations
  tests/                Isolated backend tests
frontend/
  src/
    api/                HTTP client and API methods
    components/         Shared layout and UI components
    contexts/           Authentication context
    pages/              Business, report, and assistant pages
  tests/                Frontend tests using Node's test runner
PROJECT_REQUIREMENTS.md  Product requirements
```

## Prerequisites

- Python 3.10 or newer
- Node.js 18 or newer and npm
- Git (optional, for cloning and version control)
- PostgreSQL only if you choose PostgreSQL instead of local SQLite

## Backend setup

From the project root in PowerShell:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Copy the generated value into `SECRET_KEY` in `.env`. Do not commit `.env`. Authentication requests return a safe configuration error if the signing key is missing or shorter than 32 characters.

Create and activate a virtual environment, then install the backend dependencies:

```powershell
Set-Location .\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell prevents environment activation, use the virtual-environment interpreter directly, for example `.\.venv\Scripts\python.exe`.

The root `.env.example` selects a new `backend/orbit_ai_dev.db` SQLite file, separate from the existing `backend/orbit_ai.db` workspace database. Before applying migrations, confirm that `DATABASE_URL` points to the intended local database. From `backend`:

```powershell
python -m alembic upgrade head
```

The application does not create database tables automatically at startup. Migrations are the supported schema initialization path.

Start the API from `backend`:

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API is available at `http://127.0.0.1:8000`; interactive API documentation is at `http://127.0.0.1:8000/docs`. `/health` is a liveness endpoint and does not check database connectivity.

## Frontend setup

In another PowerShell terminal:

```powershell
Set-Location .\frontend
npm ci
npm run dev
```

Vite serves the frontend at `http://localhost:5173`. `frontend/.env.example` documents `VITE_API_BASE_URL`; the default points to `http://127.0.0.1:8000`. Set it in `frontend/.env` only when the backend uses another URL. The backend CORS allowlist currently permits the two local Vite origins only.

## Environment configuration

The backend reads environment variables from the process environment, then the project-root `.env`, then `backend/.env`; existing process variables and values loaded from the root file take precedence. Prefer putting the backend settings in the root `.env` and avoid defining the same variable in multiple places.

| Variable | Required | Purpose |
| --- | --- | --- |
| `APP_ENV` | No | `development`, `test`, or `production`; defaults to `development`. Production requires PostgreSQL. |
| `DATABASE_URL` | No locally; yes in production | SQLite or PostgreSQL connection URL. Defaults to `backend/orbit_ai.db` locally if unset. |
| `SECRET_KEY` | Yes for authentication | Random JWT signing secret of at least 32 characters. |
| `JWT_ALGORITHM` | No | `HS256`, `HS384`, or `HS512`; defaults to `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Token lifetime from 1 to 1440 minutes; defaults to 60. |
| `CORS_ORIGINS` | No locally; yes for deployment | Comma-separated explicit HTTP(S) frontend origins; defaults to the two local Vite URLs. Wildcards are rejected. |
| `GEMINI_API_KEY` | No | Enables live assistant requests when a valid key is provided. |
| `GEMINI_MODEL` | No | Gemini model name; defaults to `gemini-2.5-flash`. |
| `VITE_API_BASE_URL` | No locally; yes for production builds | Frontend API base URL; defaults to `http://127.0.0.1:8000` only for local development. Production builds require a credential-free HTTPS URL. |

`backend/.env.example` contains optional Gemini-only settings for a backend-local environment file. If both root and backend `.env` files define the same key, the root value wins.

## Authentication and roles

Protected business pages and APIs require an authenticated account. Public registration creates an **employee** account; it does not allow users to choose or self-assign a privileged role. Business write permissions require an administrator or manager. There is no user/role administration page; provision the initial admin using the trusted local CLI below. The CLI has no HTTP endpoint, requires an explicit database URL and confirmation flag, and prompts for the password without echoing it.

## Initial administrator and isolated demo database

The CLI must be run from `backend`. Database URL paths are resolved relative to the project root. For a database initialized with migrations, provision its first administrator interactively:

```powershell
Set-Location .\backend
python -m app.cli create-admin `
  --database-url "sqlite:///./backend/orbit_ai_dev.db" `
  --confirm-database-target
```

The target SQLite file must already exist and have the application schema. The command uses the existing registration schema and Argon2 hashing, rejects invalid credentials, and refuses if any administrator already exists. It never accepts a password on the command line. The explicit URL and confirmation flag prevent an implicit connection to the default business database.

To create fictional demo data, choose a **new, unused** SQLite path that differs from `DATABASE_URL`:

```powershell
Set-Location .\backend
$DemoDatabase = "sqlite:///./backend/orbit_ai_demo.db"
python -m app.cli seed-demo --database-url $DemoDatabase --confirm-demo-seed
python -m app.cli create-admin --database-url $DemoDatabase --confirm-database-target
```

`seed-demo` requires the explicit opt-in flag, only accepts a new SQLite file, and refuses both the configured business database and every existing target. It creates the schema for that new file and uses existing schemas/services to add fictional products, stock, customers, suppliers, pending orders, and one cancelled sales order. The seed does not apply inventory movements; pending and cancelled statuses therefore remain consistent with the initial stock. It is intentionally not idempotent: a second run against the same path is refused. If setup fails after the new file is created, it is not deleted or overwritten; inspect it and choose a different unused path for a retry.

Run the app against the seeded database by setting the process environment before starting the backend:

```powershell
$env:DATABASE_URL = "sqlite:///./backend/orbit_ai_demo.db"
Set-Location .\backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The admin account is not part of the demo seed; create it with the second command above. Keep the password entered at the hidden prompt private.

## Tests and production build

Run backend tests from `backend`:

```powershell
python -m unittest discover -s tests -v
```

Run frontend tests and the production build from `frontend`:

```powershell
npm test
npm run build
```

Backend tests use isolated SQLite databases; they should not use the configured business database.

## Production deployment (Render + Vercel)

The repository includes a Render Blueprint in `render.yaml` and Vercel SPA routing in `frontend/vercel.json`. Connect the project to accounts you control; review the service/database plan and any billing before creating resources. The Blueprint provisions a new Render PostgreSQL database and references its private connection string. It never imports or seeds local business/demo data.

### Render backend

Create the Render Blueprint from the repository root and review its resource plan before approving it. The web service uses `backend` as its root directory, installs `requirements.txt`, runs Alembic before deploy, binds Uvicorn to `0.0.0.0:$PORT`, and exposes `/health`. Render generates `SECRET_KEY`; keep all platform-managed values in Render, not in source files.

The Blueprint sets `APP_ENV=production`. In this mode, startup rejects a missing, SQLite, or unsupported database URL instead of falling back to the local workspace database. `CORS_ORIGINS` is a dashboard-supplied value: set it to the exact HTTPS Vercel origin after that origin is known. When creating the first backend deployment before the frontend exists, use a temporary non-production origin only if the platform requires a value, then replace it with the actual Vercel origin and redeploy before browser use.

The current Alembic chain is `0de77c3f70ae` (initial schema) followed by `9c4e7a1b2d60` (numeric checks and restrictive order-item foreign keys). Its offline PostgreSQL plan was inspected; on the newly provisioned, empty database, the upgrade creates the schema and adds constraints without copying local data. Review every future migration before deployment; do not run a downgrade in production.

After the backend is deployed, create its first administrator from an authenticated Render shell using the existing hidden-password CLI:

```sh
python -m app.cli create-admin --database-url "$DATABASE_URL" --confirm-database-target
```

The Render shell opens in the service root directory (`backend`). The command requires interactive input, rejects an existing administrator, and uses the existing password hashing. It does not expose a public bootstrap route. Keep the entered password private.

### Vercel frontend

Create a Vercel project from the same authorized repository and set its Root Directory to `frontend`. Use `npm run build` and `dist` as the output directory. Set `VITE_API_BASE_URL` in the Vercel production environment to the actual HTTPS Render service origin (without `/api`); the production build rejects missing, non-HTTPS, localhost, or credential-bearing values. Redeploy after setting or changing it. The Vercel rewrite serves React Router paths from the SPA entry point.

Once Vercel returns the actual frontend URL, set Render `CORS_ORIGINS` to that exact origin and redeploy/restart the backend. Do not use wildcard origins. Configure optional `GEMINI_API_KEY` only in Render if the live assistant is intentionally enabled; it is not required for core operations.

Before declaring release, verify `/health`, login and protected routes, core business pages, logout, browser network requests, and that no public response contains secrets. Do not upload `backend/orbit_ai.db`, `backend/orbit_ai_demo.db`, or any other local database.

## Gemini assistant

Set `GEMINI_API_KEY` in the project-root `.env` to enable live assistant requests. Keep the key private and never commit it. The assistant uses a fixed HTTPS provider endpoint, bounded request/response sizes, and validated read-only tools. The repository's mocked tests do not verify live Gemini connectivity. No Gemini key is configured in the inspected workspace, so live provider behavior has not been verified.

## Current limitations and future improvements

- User and role management are not available in the UI; the first admin is provisioned through the trusted local CLI.
- CORS defaults to local development URLs. Set `CORS_ORIGINS` to an explicit deployment allowlist; wildcard origins are rejected, and credentialed requests must not use a wildcard.
- `/health` reports application liveness only, not database readiness.
- Live Gemini requests require a separately configured API key and have not been verified in this workspace.
- Production backups, monitoring, platform authorization, and operational review remain the operator's responsibility.

## Manual portfolio acceptance checklist

Browser automation was attempted during this milestone, but the integrated Chromium connection timed out. No visual browser-workflow verification is claimed; use this checklist for the remaining manual UI acceptance.

Use only a dedicated demo database created by the commands above. Do not point the backend at the existing `backend/orbit_ai.db` workspace database.

1. Open a protected route while signed out; confirm it redirects to login. Log in using the admin account created locally, visit the main navigation pages, sign out, then confirm a protected route redirects again.
2. Search products and inventory for `Flask`; confirm results and stock. Check the customer and supplier lists.
3. Create a sales order with a customer and product line. Inspect its items and total, ship it, and confirm inventory falls once. Create a second order, cancel it, and confirm inventory does not change.
4. Create a purchase order with a supplier and product line. Approve then receive it, and confirm inventory rises once. Inspect the order details and ensure a repeated receipt does not add stock again.
5. Open Reports, try available status/date filters, and download a CSV export. Confirm a file downloads and the browser console shows no app/API errors.
6. For the assistant UI, either configure a valid Gemini API key and send a question, or mock `POST /api/assistant/chat` to return `{"answer":"Demo response","tools_used":[]}` in browser automation. Without a key, expect a safe configuration error; do not treat that as a live-provider success.

The automated isolated-database API acceptance test covers login, protected access, searchable lists, order creation/details, shipment/receipt/cancellation stock behavior, reports, CSV download, and an assistant response from a controlled mock provider. It does not replace manual visual/responsive browser checks.

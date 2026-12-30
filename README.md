# E-commerce Storefront

FastAPI and PostgreSQL API with a React + Vite customer storefront. The frontend calls the API at `VITE_API_BASE_URL` (default `http://127.0.0.1:8001`). Orders do not request or collect payment.

## Local Setup

1. Install backend dependencies: `venv313\Scripts\python.exe -m pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and adjust `DATABASE_URL` if needed.
3. Start PostgreSQL with `docker compose up -d db`.
4. Apply the schema: `venv313\Scripts\python.exe -c "import sys; sys.path.remove(''); from alembic.config import main; sys.path.insert(0, '.'); main()" upgrade head`.
5. Start the API: `venv313\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001`.
6. Start the React frontend with Docker: `docker compose up --build frontend`.

The Docker frontend uses Node.js and npm inside the container, so Node.js/npm do not need to be installed on the host. Open `http://localhost:5173` after the container starts. The browser connects to the API at `http://127.0.0.1:8001`.

The API health check is at `/api/health`; interactive API documentation is at `/docs`.

## Production deployment

For the production-only Docker Compose stack using the existing AWS RDS database and S3 bucket, see [DEPLOYMENT.md](./DEPLOYMENT.md). The existing `compose.yaml` remains for local development.

## Accounts and administration

Customers can register or sign in from the storefront. The API keeps the authenticated session in an HTTP-only `session_token` cookie; the frontend calls `/api/v1/auth/me` on startup to restore the session. Sign-out revokes the current server-side session.

Set `ADMIN_EMAILS` to a comma-separated list of trusted email addresses before registering those accounts. Registration and sign-in assign the server-controlled `admin` role only for those addresses. Product reads remain public, but product creation and updates/deletes require an authenticated admin and are available in the frontend Admin panel.

Google authentication is disabled by default. To enable the backend OAuth authorization-code flow, configure `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, and a strong `OAUTH_STATE_SECRET`. Register the exact callback URL with Google. The client secret stays in the backend environment; the frontend only starts `/api/v1/auth/google/login`. Do not enable Google OAuth without HTTPS in production, and keep `SESSION_COOKIE_SECURE=true` there.
# NAF3 — Community Help Platform

A reconstructed academic full-stack MVP for local mutual aid. Members can publish requests, search by keywords, reply, exchange private messages and receive notifications.

## Stack
FastAPI, SQLAlchemy, PostgreSQL 17 (Docker), SQLite (local demo), vanilla HTML/CSS/JavaScript.

## Run locally
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```
Open http://localhost:8000. API documentation: http://localhost:8000/docs.

## PostgreSQL
Copy `.env.example` to `.env`, set a strong alphanumeric password, then run `docker compose up --build`.

## Architecture
Browser → FastAPI REST API → SQLAlchemy → PostgreSQL / SQLite.

## Current scope and limitations
Password hashing (PBKDF2), opaque bearer sessions, owner-only request closing, private messages and notifications. Search uses lexical cosine similarity, not semantic embeddings. No production deployment, email verification, rate limiting, session expiry, moderation, or real-time push yet. Use HTTPS and add these safeguards before public deployment. This is a new implementation, not a recovered copy of the original project.

## Tests
Install pytest and httpx, then run `pytest -q`. Tests use a temporary SQLite database.


## Application Screenshots

### Authentication
![Login](screenshots/01_login.png)

### Dashboard
![Dashboard](screenshots/02_dashboard.png)

### Help Requests
![Requests](screenshots/03_request.png)

### Search and Replies
![Search](screenshots/04_search_reply.png)

### Notifications
![Notifications](screenshots/05_notification.png)

### Private Messaging
![Messaging](screenshots/06_chat_closed.png)

# GatherCart — Community Shopping Application

> **"Discover products. Share good finds. Shop together."**

GatherCart is a standalone, community-powered social shopping application. Users share product links from any online store, report observed prices with clear community-reported disclaimers, curate collections, organize finds by store in an independent Organizer Cart, and collaborate on shared shopping lists with friends.

## Architecture

- **Frontend (`frontend/`)**: React, Vite, JavaScript, Tailwind CSS, React Router, Axios, Lucide React
- **Backend (`backend/`)**: Python, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL (SQLite supported for local dev/testing), Redis (with in-memory fallback for local dev/testing)
- **Authentication**: JWT access & refresh tokens, bcrypt password hashing, token revocation on logout, password reset flow

## Key Features

- **Home Community Feed**: Filter by Recent, Popular, Following, Categories, and Shopping Platforms. Like, comment, save, and add to list.
- **Discover Marketplace**: Search products, filter by store/category, sort by recent or most saved, and browse public collections.
- **Share Product & Link Safety**: Strict `http://`/`https://` validation, blocks `javascript:`/`file:`/`data:` schemes and internal URLs, normalizes URLs to detect duplicates, warns on suspicious/shortened/HTTP links, and uses a safe outbound confirmation modal.
- **Organizer Cart (`My Lists`)**: Automatically groups products by original shopping platform (Amazon, Flipkart, Zepto, Other stores), calculates subtotals only when valid community-reported prices exist, and converts carts into shared lists.
- **Collaborative Shared Lists**: Invite friends by username/email or share code, owner/editor/viewer permissions, optimistic concurrency (`version`) conflict protection, item comments, and purchase completion tracking.
- **Collections**: Public or private curated boards with share links and saving.
- **Social, Notifications & Moderation**: Follow users, privacy controls, in-app notifications, user reporting, and role-protected admin/moderator review queue.

## Local Development

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

## Automated Tests

```bash
# Backend tests
cd backend
pytest -v

# Frontend tests & production build
cd frontend
npm test
npm run build
```

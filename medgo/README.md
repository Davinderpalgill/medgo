# MedGO

Hospital task management. Managers (and their place admin) assign tasks to floor staff (helpers, couriers,
wardboys) in a chat-style thread (text, voice notes, photos); staff accept or reject (reason required), then
start and finish by sending a Start and an End photo. Everyone sees only their own branch of the hierarchy,
and the admin sees everything. All alerts stay inside the app (bell, toasts, Alerts page): MedGO never
shows browser or system notifications.

- **Backend:** Django 5, Django REST Framework, SimpleJWT, Django Channels (WebSockets)
- **Frontend:** React 18 + Vite, React Router, Recharts, plain responsive CSS
- **Database:** SQLite for local dev; PostgreSQL via `DATABASE_URL`

## Roles and hierarchy

```
Admin                                   sees everything
 └─ Place admin   (one per place)       sees their whole place
     └─ Manager   (several per place)   sees only their own team and tasks
         └─ Floor staff (Helper, Courier, Wardboy ...)   sees only tasks assigned to them
```

| Role | Can do |
|---|---|
| Admin | Sees every place, person, task and the analytics (filter by place or manager). Adds places, chooses each place's one place admin, adds place admins, managers and staff, defines the staff roles. |
| Place admin | Runs one place. Adds managers and floor staff, moves staff between managers, sees **all** of their managers' people and tasks and a dashboard broken down by manager, can create and reassign tasks for any team in the place. |
| Manager | Adds floor staff to their own team, creates and reassigns tasks for them, chats, sees their team's dashboard. **Cannot see another manager's tasks or people**, even in the same place. |
| Floor staff | See tasks assigned to them, accept / reject (reason required), start and finish with Start / End photos, chat with text, voice and photos. |

Places are also where tasks are picked up and delivered, so any place can be chosen as a pick-up or
drop-off. The rules live in `backend/accounts/hierarchy.py` and `backend/tasks/services.py`
(`visible_tasks`); the test file `backend/tests/test_hierarchy.py` pins them down.

Task status flow: `assigned → accepted | rejected → in_progress → completed`.
A rejected task is reassigned by its manager (or their place admin), which starts a new assignment;
earlier attempts are kept. Tasks belong to the manager whose staff member holds them, so reassigning to
another manager's staff (place admin only) moves the task to that team.

## Run locally

Requirements: Python 3.11+ and Node 18+ (Node 20 recommended).

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo        # demo places, place admins, managers, staff and 30 days of history
python manage.py runserver        # http://127.0.0.1:8000  (daphne serves HTTP + WebSockets)
```

`daphne` is in `INSTALLED_APPS`, so `runserver` runs the ASGI app and WebSockets work in dev.

### Frontend

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

Vite proxies `/api`, `/media` and `/ws` to `http://127.0.0.1:8000` (override with `VITE_BACKEND`).

Open http://localhost:5173 and sign in. All demo passwords are `medgo1234`:

Sign in with the **email**. Demo accounts use `<username>@medgo.local`:

| Email | Role |
|---|---|
| `admin@medgo.local` | Admin |
| `pharm_pa@`, `lab_pa@`, `rad_pa@`, `er_pa@`, `surg_pa@` `medgo.local` | Place admin of Pharmacy, Laboratory, Radiology Reception, Emergency Desk, Surgery Store |
| `pharm_m1@`, `pharm_m2@` … (same pattern per place) | Two managers per place |
| `pharm_h1@` … `pharm_h4@` … | Floor staff: h1 and h2 under m1, h3 and h4 under m2 |

Ward 4, ICU, OT 3, OPD Reception and Blood Bank exist as places but have no place admin yet; the admin
adds one on the Places or People page.

To try the hierarchy, sign in as `pharm_m1@medgo.local` in one browser (sees only m1's team), `pharm_m2@`
in another (sees only m2's) and `pharm_pa@` in a third (sees both). For the live chat, add `pharm_h1@`.

An existing database is converted by the migrations: each department's in-charge becomes the place admin
of that department's place, floor staff report to a manager (an extra in-charge, or a new "<place> Manager"
account) and the department's tasks belong to that manager. `python manage.py seed_locations` then
tops up the demo hierarchy.

**Voice notes need a secure context:** browsers only allow microphone access on `https://` or
`localhost`. To test from a phone on your network, serve the frontend over HTTPS (for example
`ngrok http 5173`) or use the phone's browser against a deployed instance.

### Tests

```bash
cd backend
pytest
```

Covers authentication, the hierarchy (who can see and create whom, moving and removing people, one admin per place), role scoping, Start/End photos, staff roles, people management, places, the status flow (including "reject needs a reason" and invalid
transitions), reassignment, notifications, message upload validation, analytics numbers, and the
WebSocket layer (auth, access control and live pushes).

## Configuration

Environment variables (all optional in dev):

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Required when `DJANGO_DEBUG=0` (the app refuses to start without it) |
| `DJANGO_DEBUG` | `0` in production (the Docker image sets it) |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts (production default: localhost only) |
| `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_BEHIND_PROXY` | `https://host` origins for the admin; `1` when TLS ends at a proxy |
| `MEDIA_ROOT`, `MEDIA_URL_TTL`, `MEDIA_ACCEL_PREFIX` | Where uploads are stored, how long media links live, nginx internal location |
| `AWS_STORAGE_BUCKET_NAME` (+ `AWS_S3_REGION_NAME`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_LOCATION`, `AWS_S3_ENDPOINT_URL`) | Store photos and voice notes in S3 |
| `DATABASE_URL` | e.g. `postgres://user:pass@localhost:5432/medgo`; default is SQLite |
| `REDIS_URL` | e.g. `redis://localhost:6379/0`. Enables the Redis channel layer. **Required when running more than one server process**; the dev default is in-memory |
| `CORS_ALLOWED_ORIGINS` | Frontend origins when not using the Vite proxy |
| `EMAIL_BACKEND`, `DEFAULT_FROM_EMAIL`, `FRONTEND_URL` | How setup links are emailed (dev prints them to the server console) |
| `VITE_API_BASE` | (frontend build) API origin if it is not served from the same host |

## Alerts

Every alert (new assignment, accepted, rejected, started, completed, new message) is shown **inside the
app**: the bell badge, a toast while the app is open, and the Alerts page. There are no browser or system
notifications, no service worker and no native `confirm`/`alert` pop-ups (confirmations are in-app
dialogs). The trade-off: someone who is not looking at MedGO will not be told until they open it. Nothing
is stored or sent through Google or Microsoft push services.

## Deploying

### 1. Hand over a clean copy

```
python scripts/make_release.py        # writes ../medgo-release-YYYYMMDD.zip
```

The zip holds source and deployment files only: no dev database or its backups, no uploaded media, no
`.venv` / `node_modules`, no `.env` (only `.env.example`). Do not zip the project folder by hand.

### 2. Run it with Docker

Needs Docker with the compose plugin and a server with a hostname people can reach over **HTTPS** (the
camera for Start / End photos and the microphone only work on `https://` or localhost).

```
cp .env.example .env        # fill in the required values: secret key, DB password, host name
docker compose up -d --build
docker compose exec backend python manage.py create_admin --email admin@hospital.org   # asks for a password
```

| Container | What it does |
|---|---|
| `web` | nginx: serves the built React app, forwards `/api`, `/ws`, `/admin` to `backend`, streams chat media |
| `backend` | Django + daphne (REST and WebSockets). Runs migrations and `collectstatic` on start |
| `db` | PostgreSQL 16, data in the `dbdata` volume |
| `redis` | Channel layer for live chat and alerts |

`web` listens on port 80 (`WEB_PORT`). Put your HTTPS terminator or load balancer in front of it and have
it send `X-Forwarded-Proto: https` and the original `Host`. Updates: unzip the new release over the old
one and run `docker compose up -d --build` again; migrations run automatically.

**First admin.** There is no demo data in production (do not run `seed_demo`: its accounts share a known
password). `create_admin` makes the first admin; sign in with that email, then add the places and people
in the app. Each person gets a setup link by email, so configure `EMAIL_*` in `.env` (otherwise the links
only appear in `docker compose logs backend`).

### 3. Chat photos and voice notes

Chat text lives in the database. Photos and voice notes are files, stored in one of two places:

| Storage | When | Setup |
|---|---|---|
| **Docker volume `media`** (default) | One server | Nothing to do. Back the volume up together with the database |
| **S3 bucket** | Several servers, easy backups, retention rules | Set `AWS_STORAGE_BUCKET_NAME` (and region and credentials, or an IAM role) in `.env`. Any S3-compatible service works through `AWS_S3_ENDPOINT_URL` |

For S3 keep the bucket **private** (block all public access). The app needs `s3:PutObject` and
`s3:GetObject` on it. Files already in the volume are not moved automatically: copy `media/` into the
bucket (same paths, e.g. `aws s3 sync`) when switching.

**Access control.** There is no public `/media/` path. The API puts a signed link
(`/api/media/<token>/`) inside a message only for people who may read that task's chat. The link does not
reveal the storage path, is rejected if altered, and stops working after `MEDIA_URL_TTL` seconds (default 8
hours; the app asks for fresh links whenever a chat is opened). With local storage nginx then streams the
file from a path that is not reachable from outside (`X-Accel-Redirect`); with S3 the browser is redirected
to a 5-minute presigned URL. Anyone who is *given* a link can use it until it expires, so treat links like
passwords while they are valid.

Uploads: voice up to 5 MB, photos up to 10 MB (`MAX_VOICE_BYTES`, `MAX_PHOTO_BYTES`). Photos are verified
with Pillow. Add antivirus scanning if your policy requires it. Plan disk or bucket space for roughly 1 to
3 MB per task with photos, and decide how long to keep old files.

### Without Docker

Run `daphne -b 0.0.0.0 -p 8000 medgo.asgi:application` behind a reverse proxy that forwards WebSocket
upgrades on `/ws/`, with `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DATABASE_URL` and `REDIS_URL` set, serve
`frontend/dist` (`npm run build`) from the proxy, and mirror the `location` blocks in `frontend/nginx.conf`
(including the internal media location, or use S3).

## API overview

All endpoints are under `/api/` and need `Authorization: Bearer <access token>` except login.

| Endpoint | Purpose |
|---|---|
| `POST auth/login/`, `POST auth/refresh/`, `GET auth/me/` | JWT auth |
| `tasks/` (`?status=&priority=&assigned_to=&manager=&place=`) | List / create (manager or place admin) / retrieve; scoped by the hierarchy. `place` = pick-up or drop-off |
| `POST tasks/{id}/accept`, `reject` (`{reason}`), `reassign` (`{assigned_to}`) | Status transitions. Starting and completing happen only through Start / End photos |
| `GET/POST tasks/{id}/messages/` | Chat. POST JSON for text, multipart (`kind`, `file`, `duration_sec`, `tag`) for voice/photo. `tag=start` starts the task, `tag=end` completes it (assigned helper only) |
| `POST auth/login/` `{email, password}`, `POST auth/set-password/` `{email, code, password}`, `POST users/{id}/invite/` | Sign in; first-time password; fresh setup link (for anyone in your branch) |
| `notifications/`, `notifications/unread-count/`, `POST notifications/{id}/read/`, `POST notifications/read-all/` | Notifications |
| `locations/` (`?mine=1`) | Places. **Only the admin** adds, edits or removes them and picks each place's one place admin (`admin`). Everyone reads the list; `mine=1` returns the place you belong to |
| `staff-roles/` | The job titles (Helper, Courier, Wardboy ...). Anyone can read; only an admin can add or remove |
| `users/` (`?role=&staff_role=&parent=&place=&search=&include_inactive=`) | People in your branch. Admin adds place admins (`place_id`), managers (`parent` = place admin) and staff (`parent` = manager); a place admin adds managers and staff; a manager adds staff. `PATCH parent` moves staff between managers. Removing deactivates, and is refused while people still report to them |
| `analytics/summary/` (`?from=&to=&staff_role=&search=&place=&manager=`) | Dashboard numbers for your branch: a manager's team, a place admin's managers (rows per manager), the admin's everything (rows per place) |

WebSockets (`?token=<access token>`): `ws/tasks/{id}/` streams `message.created` and `task.updated`;
`ws/notifications/` streams `notification.created`. Sockets are server-to-client; clients send via REST.

### Analytics definitions

- **Assigned / accepted / rejected / pending** count assignment attempts made in the date range, so a task
  rejected and then reassigned counts as two assignments.
- **Completed** counts tasks created in the range that are now completed.
- **Avg. acceptance time**: assigned → accepted. **Avg. completion time**: accepted → completed.
- **Avg. trip time**: the helper's Start photo → End photo (server timestamps), for tasks that have both.
- **Role filter**: `staff_role` narrows every number and the people table to one kind of staff.
- **Peak hours** bucket assignments by hour of day (server time zone, UTC by default; change `TIME_ZONE`).

### Photos, roles and places

**Start / End photos.** The chat has a camera button. It opens the live camera only; there is no file
picker or gallery, so photos are taken on the spot. After the shot the helper can send it as **Start**
(at the pick-up), **End** (at the drop-off) or without a tag. Tagged photos carry a badge and the
**server's** timestamp (the phone cannot set it). **They are how a task moves along:** a Start photo
starts the task (once, and only after it is accepted) and an End photo completes it (only after it has
started). There are no separate Start / Complete buttons or endpoints, and the camera greys out the
button that does not apply. Only the assigned helper can tag. The Source → Destination flowchart on
every task lights up from these two photos, and the dashboards use them for trip time.
Camera access needs HTTPS or `localhost`. Browsers cannot guarantee a camera-only capture on a server
that is not controlled, so the API itself still accepts photo uploads from a custom client; the app does
not offer one.

**Staff roles.** Only an admin defines the job titles (Helper, Courier, Wardboy ...) on the People page.
Floor staff must have one. Managers and place admins choose from the list when adding people and when
assigning tasks, and the dashboards can be filtered by role.

**People.** The admin adds, edits and removes anyone: place admins (choosing a place that has none),
managers (choosing their place admin) and floor staff (choosing their manager). A place admin adds managers
and floor staff under their managers and can move staff between their managers; a manager adds floor staff
to their own team only and cannot change role or boss. Removing deactivates the account so task history is
kept, and is refused while people still report to that person (move or remove them first). Removing a
place admin frees the place for a new one.

**Email sign-in and first password.** People sign in with their email (any capitalisation; one
account per email). Whoever adds a person enters the email only: no password. The person gets a setup
link by email (printed in the server console in development; set `EMAIL_BACKEND`, `EMAIL_HOST` ...
and `FRONTEND_URL` for real delivery) and it is shown once to the person who added them, so it can be
sent by hand. The link opens **/setup**, where they choose their own password and are signed in. It
works once and expires after 3 days, so knowing someone's email address alone cannot claim the
account. *Reset password* / *Setup link* on the People page makes a fresh link.

**Places.** Only the admin adds, edits and removes places and chooses each place's single place admin
(one place admin runs one place). A place admin lands on **My place**: a tile for each of their managers
with team size and open / in-progress counts; a tile opens that manager's team and tasks and has **New
task** for that team. A manager lands on **Tasks** and sees only their own team's.

## Project layout

```
backend/   medgo/ (settings, asgi, urls) · accounts (users, hierarchy rules) · tasks (models, services, API) · chat · notifications · analytics · common · tests
frontend/  src/ api · auth · hooks · notifications · components (chat, charts) · pages · styles
```

Status transitions live in `backend/tasks/services.py`; every change records an audit event, posts a
system message into the chat, creates notifications and broadcasts over WebSockets.

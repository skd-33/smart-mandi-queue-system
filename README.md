# Smart Mandi Queue and Procurement Status Management System (prototype)

Community Based Project (SDC), Bangalore Institute of Technology, 2026-27.
A small web app that lets farmers **book a slot at a procurement centre**, get a **token**, see their **queue position** and
**procurement / payment status**, while the centre administrator manages slots, check-in, weighing and status updates.

> Prototype only. It does **not** move money, integrate with government systems or store Aadhaar / bank details.
> All seeded users and the centre are **demo data**.

## Run it
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/seed.py            # creates instance/smartmandi.sqlite with demo data
python run.py                     # open http://127.0.0.1:5000
```
Demo logins (two separate login pages: **Farmer** `/login` and **Mandi owner** `/admin/login`):
**Mandi owner** `9000000001 / admin123` · **Farmers** `9000000002 / manjunath@123` (Manjunath Gowda), `9000000003 / basavaraj@123` (Basavaraj Patil), `9000000004 / lakshmi@123` (Lakshmi Naik).
The farmer and mandi-owner areas use separate session cookies, so one browser can show both at once (farmer in one tab, owner in another).
To add these 3 farmers to a live site: `flask --app app seed-farmers` (demo use only; the passwords are guessable).
(or register a new farmer). Set `SECRET_KEY` (see `.env.example`) for anything beyond local demo.

## Test
```bash
python -m pytest -q
```
`tests/test_smart_mandi.py` implements test cases **T1-T12** of Table 5.2 in the report (plus extras: CSRF, queue order, open-redirect).

## Architecture (layered, see report Fig 4.1)
| Layer | Folder | Rule |
|---|---|---|
| Routes | `app/routes/` | validate input, check role, call services only |
| Services | `app/services/` | all business rules: `booking`, `queue`, `status` (state machine), `payment` |
| Data access | `app/db/` | `schema.sql`, connection helper, `transaction()` (BEGIN IMMEDIATE) |
| UI | `app/templates/`, `app/static/` | mobile-first, plain HTML/CSS |

Key design rules (each has a test):
* Slot capacity is checked inside one write transaction, so two farmers cannot take the last place (T5).
* `UNIQUE(farmer_id, slot_id)` blocks duplicate bookings (T6).
* Status changes go only through `services/status.py`; invalid jumps are rejected (T9) and every change writes `status_history`.
* Queue = `WAITING` bookings of the centre and date, ordered by check-in time.
* Payment status is admin-only and can move past *Pending* only after procurement is completed (T11).
* Server-side role checks on every route (T1), hashed passwords (T2), CSRF token on every POST.

## Status lifecycle
Slot Booked → Confirmed → Farmer Arrived → Waiting in Queue → Weighing / Inspection → Procurement Completed
(with Cancelled, Missed Appointment, On Hold, Rejected). Check-in performs *Arrived → Waiting* in one step.

## Repository layout
```
app/            Flask application (routes, services, db, templates, static)
scripts/seed.py demo data
tests/          pytest suite (T1-T12 + extras)
docs/           notes and diagrams
run.py          local dev server
```

## Languages
English and Kannada (ಕನ್ನಡ). Use the language button in the header; the choice is remembered in a cookie, and a first visit follows the browser language.
All text lives in `app/i18n.py` (English text is the key). To add or fix a translation, edit the `_KN` dictionary;
`tests/test_i18n.py` fails if any text shown by the app has no Kannada entry.

## Not done yet / ideas
Hindi labels, SMS/WhatsApp alerts, QR check-in, multiple centres per admin, PostgreSQL, deployment.

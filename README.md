# BorrowTech

BorrowTech is a web-based IT laboratory equipment borrowing and inventory management system built with Django and PostgreSQL. Students can check live hardware availability and submit equipment reservations, while lab custodians manage equipment records, approve or reject requests, track hardware handovers, and process returns.

**Author:** Elisha Mel Altair Narisma (BSIT – Section G2)  
**Deployed Application:** https://borrowtech.onrender.com

---

## Tech Stack

- **Backend:** Python, Django 6.1, Gunicorn
- **Frontend:** Django Templates, Tailwind CSS
- **Database:** PostgreSQL (Supabase)
- **Hosting:** Render

---

## Implemented Features

- **Accounts & Access Control:** User registration (Student and Lab Custodian roles), login via username or email, logout, profile updates, password changes, and role-protected Student/Custodian dashboards.
- **Equipment Inventory:** Searchable and filterable equipment catalog with live stock counts and custodian CRUD management (`Add`, `Edit`, `Delete` with confirmation).
- **Borrowing & Return Workflow:** Student reservation submission (enforcing stock limits, max 3 active/pending requests, max 7-day loan window, and double-booking prevention), editing of pending requests, cancellation with confirmation, custodian approval/rejection, atomic hardware handover stock deduction, and return condition inspection with stock restoration.
- **Error Handling:** Custom 404 and 500 error pages.

---

## Test Accounts

| Role | Username | Password |
| :--- | :--- | :--- |
| IT Student | `it_student` | `StudentPass2026!` |
| Lab Custodian | `lab_custodian` | `CustodianPass2026!` |
| Superuser / Admin | `admin` | `AdminPass2026!` |

---

## Local Setup

1. Clone the repository and enter the project folder:
   ```bash
   git clone https://github.com/ElishaMelAltairNarisma/BorrowTech-Narisma-ElishaMelAltair-G2.git
   cd BorrowTech-Narisma-ElishaMelAltair-G2
   ```
2. Create and activate a virtual environment, then install dependencies:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate      # Windows
   # source venv/bin/activate   # macOS / Linux
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and configure `SECRET_KEY`, `DEBUG=True`, and your PostgreSQL/Supabase `DATABASE_URL` (or discrete `DB_*` settings).
4. Run database migrations and seed sample data:
   ```bash
   python manage.py migrate
   python manage.py seed_borrowtech
   ```
5. Start the development server:
   ```bash
   python manage.py runserver
   ```

---

## Deployment Steps (Render + Supabase)

1. Created a PostgreSQL database on Supabase and copied the connection string.
2. Configured `borrowtech_project/settings.py` to read `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and `DATABASE_URL` from environment variables.
3. Added `build.sh` to install dependencies, collect static files (`python manage.py collectstatic --no-input`), and apply migrations (`python manage.py migrate`).
4. Created a Render Web Service connected to the `main` branch with:
   - **Build Command:** `./build.sh`
   - **Start Command:** `gunicorn borrowtech_project.wsgi:application`
5. Set Render environment variables: `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and `DATABASE_URL`.
6. Seeded initial user accounts and sample equipment records on the hosted database.

---

## Running Tests

```bash
python manage.py test
```

---

## Documentation

- Software Design Document: [`docs/BorrowTech-Narisma-ElishaMelAltair-G2-SDD.pdf`](docs/BorrowTech-Narisma-ElishaMelAltair-G2-SDD.pdf)

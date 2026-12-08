# IT Hardware Asset Management (ITAM / HAM)

A ServiceNow-inspired starter application for managing the IT hardware lifecycle.

## Features
- Dashboard with asset counts, status distribution, warranty alerts and recent activity
- Hardware inventory with search and status/type filters
- Create and view assets (asset tag, serial, model, category, purchase cost, warranty, vendor, location)
- Employee, department, location and vendor master data
- Assign assets to employees and record returns
- Maintenance / repair work orders
- Asset lifecycle status and audit trail
- CSV export
- Swagger API documentation at `/docs`
- SQLite by default; PostgreSQL supported through `DATABASE_URL`

## 1. Open in VS Code
Extract the ZIP, then open the `itam_ham_project` folder in VS Code.

## 2. Create a virtual environment
Windows PowerShell:
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```
Windows CMD:
```bat
py -m venv .venv
.venv\Scripts\activate.bat
```
Ubuntu / macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 3. Install dependencies
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 4. Start the application
```bash
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000

API documentation: http://127.0.0.1:8000/docs

The database `itam.db` is created automatically on first run. Demo departments, locations, employees, vendors and sample assets are inserted automatically when the database is empty.

## 5. PostgreSQL option
1. Create a database in pgAdmin named `itam_db`.
2. Copy `.env.example` to `.env`.
3. Install `python-dotenv` if you want automatic `.env` loading, or set `DATABASE_URL` in your terminal before starting the app:
   - PowerShell:
     `$env:DATABASE_URL="postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/itam_db"`
   - Linux/macOS:
     `export DATABASE_URL="postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/itam_db"`
4. Start the application again. Tables are created automatically.

## Main folders
```text
itam_ham_project/
├── app/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── seed.py
│   ├── templates/
│   └── static/
├── requirements.txt
├── .env.example
└── README.md
```

## Notes
- This is a functional local development/training starter, not a production-hardened enterprise deployment.
- Before production use, add authentication/role-based access, CSRF protection, backups, migrations (Alembic), centralized logging and HTTPS.
- Asset tags and serial numbers are unique. Use real employee/vendor details before operational use.

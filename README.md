# CARTORA – E-Commerce Web Application

A beginner-friendly Flask + MySQL online store with customer accounts, admin access, product catalogue, cart, Cash on Delivery checkout, order tracking and JSON APIs.

## 1. Requirements
- Python 3.10+
- MySQL Server running
- VS Code

## 2. Database
Open MySQL Workbench or MySQL Command Line and run:
```sql
CREATE DATABASE cartora_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

## 3. Setup in VS Code terminal (Windows PowerShell)
```powershell
python -m venv .venv
.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```
Open `.env` and replace `YOUR_MYSQL_PASSWORD` with your actual MySQL password. If your MySQL root user has no password, leave the section after `root:` empty: `mysql+pymysql://root:@localhost/cartora_db`.

## 4. Run
```powershell
python app.py
```
Open http://127.0.0.1:5000

## 5. Create admin account
1. Register normally through the website.
2. In MySQL Workbench run (replace with the email used to register):
```sql
USE cartora_db;
UPDATE user SET role='admin' WHERE email='your-email@example.com';
```
3. Log out and log in again. Open `/admin`.

Do not expose admin access publicly. Use a strong password and change SECRET_KEY before deployment.

## 6. Main routes
- `/` home
- `/products` catalogue and search
- `/register`, `/login`, `/logout`
- `/cart`, `/checkout`, `/orders`
- `/admin`, `/admin/products`, `/admin/orders`

## 7. JSON API
- `GET /health` – health check
- `GET /api/products` – list products
- `GET /api/products/<id>` – product details
- `GET /api/orders` – current logged-in user's orders (session login required)

Test public APIs in a browser or Postman. Example: `http://127.0.0.1:5000/api/products`.

## 8. Checkout note
Checkout records an order using Cash on Delivery. It does not collect card details or process real payments. Real payment gateways require a verified merchant account and server-side integration.

## 9. Deployment (Render)
- Push this project to GitHub.
- Create a Render Web Service connected to the repository.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Add environment variables `SECRET_KEY` and `DATABASE_URL`.
- Use a hosted MySQL-compatible database and put its connection URL in `DATABASE_URL`. Do not use localhost for a cloud deployment.
- Ensure the database is reachable from Render before testing the deployed site.

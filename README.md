# Asterisko Artisan Coffee - Inventory Management System

An offline-first, role-guarded inventory and point-of-sale web app built for Asterisko Artisan Coffee. Built with PHP 8.2, MySQL 8, Tailwind CSS, and Dexie.js IndexedDB, it handles live sales with automatic recipe stock deduction, physical shift variance checks, browser-based OCR and barcode delivery intake, waste logging, purchase orders, financial reports, and system diagnostics.

---

## Table of contents

- [Key features](#key-features)
- [System architecture](#system-architecture)
- [Getting started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Environment setup](#environment-setup)
  - [Running the local server](#running-the-local-server)
- [Cloud deployment](#cloud-deployment)
  - [Vercel (Serverless PHP)](#vercel-serverless-php)
  - [Render (Docker)](#render-docker)
- [Cloud database and troubleshooting](#cloud-database-and-troubleshooting)
- [Demo accounts](#demo-accounts)
- [Technology stack](#technology-stack)

---

## Key features

1. **Role-based access control and audit trail**
   - Three roles: `Owner`, `Admin` (Manager), and `Staff` (Barista).
   - Supplier unit costs, financial summaries, and admin pages are hidden and server-blocked (`403`) for `Staff`.
   - Every stock change, role denial, and login lockout writes to `audit_logs`.

2. **Sales POS with per-item counters and auto-deduction**
   - `pages/sales.php` provides inline `−` / number input / `+` counters for every menu item alongside a drink customization modal (temperature, size, add-ons, notes).
   - Completing a sale locks the required `stock_items` rows (`FOR UPDATE`), deducts recipe ingredients from `menu_item_ingredients`, and records rows in `coffee_orders`, `coffee_order_items`, `sales_records`, and `audit_logs`.
   - `pages/orders.php` redirects to `pages/sales.php` so existing bookmarks keep working.

3. **Unified offline-first PWA sync (Dexie IndexedDB)**
   - Both `pages/sales.php` and `pages/count.php` store offline transactions in one shared Dexie IndexedDB database (`AsteriskoOfflineDB`), managed by `assets/js/offline-engine.js` and cached by `sw.js`.
   - When the connection returns, `syncOfflineOutbox()` posts queued coffee sales (`orders`), manual deductions, and physical stock counts to `api/sync.php`.
   - Server sync enforces UUID and `order_number` idempotency, commutative delta math, and `[OFFLINE SYNC CONFLICT]` tagging when cached stock differs from live database balances.

4. **Physical shift counts and variance reporting**
   - Supports Opening Shift, Closing Shift, and Shift Handover counts with live variance badges.
   - Variances above 100% require an explanation note and supervisor confirmation on both the client and `api/sync.php` (`ERR-SYNC-422`).
   - `pages/variance_report.php` filters shortages and surpluses with CSV export.

5. **Delivery intake with OCR and camera barcode scanning**
   - Upload invoice photos (server-validated with `finfo` MIME checks) and parse items in-browser using Tesseract.js v5 with no external OCR API keys.
   - Scan item barcodes live with `html5-qrcode`, matching against `stock_items` and `supplier_mappings`.

6. **Waste logging, purchase orders, and financial reports**
   - Log shift waste and spoilage (`pages/waste.php`) with daily totals and top causes.
   - Generate purchase orders and pre-orders (`pages/purchase_orders.php`) with printable views and one-click receiving.
   - Track monthly gross sales, COGS, waste cost, and gross profit (`pages/financial_report.php`) with CSV and `.xls` export.

7. **Low-stock alerts, diagnostics, and SQL backups**
   - Reaching or dropping below Reorder Point (`quantity <= reorder_point`) logs a `low_stock_alert` and sends an optional Discord webhook embed (`DISCORD_WEBHOOK_URL`).
   - `pages/diagnostics.php` probes `/api/ping.php?diag=1` to check Aiven MySQL TLS latency, PHP extensions, writable directories, and 24-hour fault counts.
   - `pages/backup.php` (`Owner` only) creates downloadable `.sql` dumps across all 15 tables with a 7-snapshot retention cap.

8. **Security hardening**
   - `.env` configuration loader, CSRF tokens on every state-changing form and AJAX call, brute-force login lockout (5 failed attempts per 5 minutes), `session_regenerate_id(true)` on login, and an HMAC-signed `ASTE_SESS` cookie bridge for stateless serverless PHP.

---

## System architecture

```text
├── .env                                # Local database credentials (git-ignored)
├── .env.example                        # Environment variable template
├── Dockerfile                          # PHP 8.2 Apache container for Render
├── vercel.json                         # Vercel Serverless PHP build & routing config
├── manifest.json                       # PWA manifest (start_url: /pages/sales.php)
├── sw.js                               # Service Worker (offline shell & background sync)
├── index.php                           # Entry router (redirects to login or dashboard)
│
├── config/
│   └── db.php                          # .env loader, PDO TLS connection & ASTE_SESS cookie bridge
│
├── includes/
│   ├── authguard.php                   # requireLogin(), requireRole(), CSRF token validation
│   ├── alerts.php                      # ROP threshold checks & Discord webhook notifications
│   ├── cache_helper.php                # Catalog cache versioning (system_cache_meta)
│   ├── diagnostics.php                 # Watchdog health checks & error code registry
│   ├── head.php                        # Tailwind config, Dexie.js, offline-engine & SW bootstrap
│   ├── sidebar.php                     # Desktop sidebar & mobile bottom tab bar
│   └── topbar.php                      # Global search, connectivity pill & theme toggle
│
├── api/
│   ├── vercel_router.php               # Serverless front-controller for /pages/*.php
│   ├── sync.php                        # Transactional offline/online sync endpoint
│   └── ping.php                        # Connectivity heartbeat & ?diag=1 health probe
│
├── assets/
│   ├── app-enhancements.css            # Brand theme, dark mode & touch-target rules
│   └── js/offline-engine.js            # Shared Dexie IndexedDB store & outbox sync engine
│
├── pages/
│   ├── login.php                       # Sign-in portal with 5-attempt rate limiter
│   ├── logout.php                      # Session & ASTE_SESS cookie sign-out
│   ├── dashboard.php                   # Live inventory overview, quick actions & audit log
│   ├── sales.php                       # Coffee sales POS with item counters & manual deductions
│   ├── orders.php                      # Legacy 302 redirect to sales.php
│   ├── count.php                       # Physical shift stock count (Dexie IndexedDB)
│   ├── waste.php                       # Waste & spoilage tracking
│   ├── delivery_intake.php             # Tesseract.js OCR & camera barcode delivery intake
│   ├── purchase_orders.php             # Purchase order & pre-order generator
│   ├── variance_report.php             # Physical count discrepancy analytics & CSV export
│   ├── financial_report.php            # Monthly P&L summary & CSV / Excel export
│   ├── manage_items.php                # Stock items catalog & reorder points
│   ├── manage_menu.php                 # Drink catalog & recipe ingredient formulas
│   ├── manage_suppliers.php            # Supplier profiles, lead times & OCR mappings
│   ├── manage_users.php                # Owner user administration
│   ├── diagnostics.php                 # Watchdog status LEDs & structured fault logs
│   └── backup.php                      # Owner on-demand SQL backup utility
│
├── database/
│   ├── aste_inventory.sql              # Full schema & initial seed data
│   └── create_orders_schema.php        # POS menu & order tables migration script
├── uploads/invoices/                   # Uploaded invoice scans (/tmp fallback on serverless)
└── backups/                            # Stored SQL snapshots (/tmp fallback on serverless)
```

---

## Getting started

### Prerequisites

- **PHP 8.1+** with `pdo_mysql`, `json`, `mbstring`, and `fileinfo` enabled
- **MySQL 8.0+** (local or cloud instance such as Aiven MySQL)
- A modern browser (Chrome, Edge, Firefox, or Safari)

### Environment setup

1. Clone the repository:
   ```bash
   git clone https://github.com/yhonnah/CPECAPS-Asterisko-Inventory-Management-System.git
   cd CPECAPS-Asterisko-Inventory-Management-System
   ```
2. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
3. Fill in your database credentials in `.env` (keep `.env` out of Git):
   ```env
   DB_HOST=your-mysql-host.aivencloud.com
   DB_PORT=13670
   DB_NAME=aste-inventory
   DB_USER=your_db_user
   DB_PASS=your_db_password
   DB_SSL_MODE=require
   DISCORD_WEBHOOK_URL=
   ```
4. Import `database/aste_inventory.sql` into your MySQL schema using MySQL Workbench or the MySQL CLI.

### Running the local server

Start PHP's built-in server from the project root:

```bash
php -S localhost:8000
```

If `php` is not on your `PATH`, invoke it directly (for example `C:\xampp\php\php.exe -S localhost:8000` on Windows XAMPP or `/opt/homebrew/bin/php -S localhost:8000` on macOS). Then open `http://localhost:8000`.

---

## Cloud deployment

### Vercel (Serverless PHP)

The repository is configured for Vercel via `vercel.json` and `api/vercel_router.php`:

1. Static assets (`assets/`, `sw.js`, `manifest.json`) are copied to `public/` during build so `.php` source files are never served as static downloads.
2. Requests to `/` and `/pages/*.php` route through `api/vercel_router.php` on the `vercel-php@0.7.3` runtime.
3. Because serverless containers do not share local PHP session files, `config/db.php` mirrors session state through an `HttpOnly` HMAC-signed `ASTE_SESS` cookie, and file storage (`logs/`, `uploads/invoices/`, `backups/`) falls back to `sys_get_temp_dir()` when the bundle directory is read-only.
4. Set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASS`, `DB_SSL_MODE`, and optional `DISCORD_WEBHOOK_URL` in **Vercel Project Settings -> Environment Variables**, then push to `main` or run `vercel --prod`.

### Render (Docker)

The repository also includes a `Dockerfile` built on `php:8.2-apache` with `pdo_mysql` and `mod_rewrite`:

1. Create a new **Web Service** in Render connected to this repository with runtime set to **Docker** and branch set to `main`.
2. Add the same `DB_*` and optional `DISCORD_WEBHOOK_URL` variables under **Environment**.

---

## Cloud database and troubleshooting

If you see `SQLSTATE[HY000] [2002] php_network_getaddresses: getaddrinfo failed`:

1. Open the Aiven Console and confirm the MySQL service is **Running** (powered-off or standby services unpublish DNS records).
2. Confirm `DB_HOST`, `DB_PORT`, `DB_USER`, and `DB_PASS` match the service overview in `.env` and your hosting environment variables.
3. Check `/pages/diagnostics.php` (as `Admin` or `Owner`) or hit `/api/ping.php?diag=1` to inspect live database latency and error codes.

---

## Demo accounts

Default seeded accounts use password **`aste123`** (change demo passwords before production use):

| Username | Role | Access |
| :--- | :--- | :--- |
| `owner` | Owner | Full access including User Management and Database Backups |
| `manager` | Admin | Operations, Financials, Purchase Orders, Catalog, Menu, Suppliers, Diagnostics |
| `barista` | Staff | Dashboard, Sales POS, Stock Count, Deliveries, Waste (prices and admin pages masked) |

---

## Technology stack

- **Backend:** Vanilla PHP 8.2, PDO (MySQL with TLS), CSRF validation, HMAC cookie session bridge
- **Database:** MySQL 8.0 (Aiven Cloud MySQL)
- **Frontend:** HTML5, Vanilla JavaScript, Tailwind CSS (Asterisko Navy `#0C2340` and Orange `#F28C28` with Dark Mode), Chart.js
- **Offline and capture:** Dexie.js IndexedDB (`AsteriskoOfflineDB`), Service Worker PWA (`sw.js`), Tesseract.js v5 (client-side OCR), `html5-qrcode` (camera barcode scanner)

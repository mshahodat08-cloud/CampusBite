# AUT CampusBite — approved design implementation

**University canteen design prototype for AUT Tashkent.** The student-facing homepage was rebuilt to closely match the approved visual reference while keeping an existing Flask ordering backend. This is not an official AUT service or university-authorized brand deployment.

## Quick start (Windows PowerShell)

```powershell
cd CampusBite_AUT_Complete
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Visit http://127.0.0.1:5000. Alternatively double-click `RUN_LOCAL_WINDOWS.bat` after extraction. If Windows blocks PowerShell activation, use `.venv\Scripts\python.exe -m pip install -r requirements.txt` followed by `.venv\Scripts\python.exe app.py`.

## Included

- Student homepage matching approved AUT CampusBite mockup (`templates/index.html`, `static/aut-premium.css`, `static/aut-premium.js`)
- **Local WebP photos** in `static/images/` — no hotlinked Unsplash images on the homepage, seven featured product photos load locally
- Responsive layouts, product quantities, cart, sample menu filtering, favourites for registered users
- SQLite-backed prototype orders, pickup slot caps, test payment, tracking via private code
- Student registration/login/logout, profile, and staff/manager interfaces inherited from V5.2
- In-app notifications for wishlist actions, order placement and changes to an authenticated student's order lifecycle (GET `/api/notifications`). While the page is open, order events are polled every ~12 seconds. **No email/push notifications** and no guarantee of delivery while closed.

## Demo limitations

- All menu items, prices, availability, nutrition and allergens are demo-only, not confirmed by AUT kitchen.
- Photos are generated illustrative food images; the campus-life scene and hero reference are AI-generated mockup assets, **not verified photographs of AUT**. The "AUT" typography is a demo wordmark; official logo licensing/brand approval is pending.
- Old SQLite V5.2 database architecture remains. PostgreSQL migration, production identity integration, security audit, real payments, SMS/email/push and large-scale load tests are **not included**. Do not use live student identities, reuse sensitive passwords, or charge real money.
- An offline standalone HTML preview is available separately. It demonstrates layout and local images; it cannot access live authentication, order or notification endpoints without the Flask server.
- A real queue length is not measured; order status and pickup-slot counts reflect demo database events, not physical kitchen queue.
- Images for unfeatured legacy items remain represented by broad category photos in the database. The homepage shows only curated items that have matching locally included food photography.

## Setup for staff and manager

```powershell
python setup_account.py
```

Create separately named accounts with distinct passwords (12+ characters). Access staff at `/staff/login` and managers at `/manager/login`. The two portals check credentials against distinct backend roles. Student accounts are at `/student/auth`. All POST requests use session CSRF tokens.

## Run checks

```powershell
python -m py_compile app.py
node --check static/aut-premium.js
python -m pytest -q tests
```

The project was checked with Python syntax validation, Jinja rendering, JS syntax validation, and a desktop browser test of seven featured images, adding to cart, notification drawer, hero slide controls, and page errors. **Flask could not be installed in the authoring environment because network/DNS access was unavailable**, so complete backend integration tests have not been verified in this build.

## Approval and deployment

**No deployment performed.** Review the design and functions in a local browser and approve them before any hosting, university pilot, or GitHub push. AUT brand use, food data, pricing and photo rights should be verified prior to public release.

## Student login, order and role rules (updated)

- Login/Register always appear in the mobile header for guests.
- Guests can browse, but **cannot place orders**: backend `POST /api/orders` returns HTTP 401 without a student session.
- Registered students get in-app, database-backed favourite/order notifications. The page polls every 12s while open. Push/SMS/email are not implemented.
- Staff accounts cannot use manager pricing/catalog endpoints; manager accounts cannot use kitchen order-status controls.
- Create individually named staff and manager accounts with **different passwords** (12+ characters) using `python setup_account.py` and `python setup_account.py`. Do not use sample passwords.
- All existing AUT food photos remain locally bundled.


## QA revision
See `QA_REPORT.md` and run `python -m pytest -q`. The end-to-end test requires Flask installed and is not verified in the authoring environment. Account creation: use `python setup_account.py` twice; it prompts for passwords instead of putting them in shell history.

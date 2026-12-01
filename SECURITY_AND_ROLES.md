# AUT Dining — roles and login

- Student: `/student/auth` (registration and login). Guests may browse only; server requires student session for every order.
- Staff: `/staff/login` — own username/password, can update preparation states, verify pickup, confirm counter payments, and toggle availability.
- Manager: `/manager/login` — distinct username/password, can manage menu items, prices, categories and view reports. Cannot impersonate staff for order status updates.
- Existing accounts are never pre-seeded; create them locally after initializing DB: `python create_staff.py kitchen01 YOUR_STRONG_PASSWORD staff` and `python create_staff.py manager01 A_DIFFERENT_STRONG_PASSWORD manager`. Replace placeholders with unique passwords of 12+ characters; no shared credentials.
- Test data, no real payment. SQLite for prototype; production auth/session hardening, backups and managed database required before public deployment.
- Notification updates are polled while the student's page is open. No push notifications when the browser/site is closed.

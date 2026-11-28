# CampusBite — Staff and Manager features (demo)

This update adds five operations features without changing student homepage markup or visual styles.

## Routes and permissions

| Feature | Staff | Manager |
| --- | --- | --- |
| New Order Alert | `/staff#new-alerts`, `GET /staff/api/order-alerts` | Not allowed |
| Low Stock Management | `/staff#inventory`, `POST /staff/inventory/<id>` | Not allowed |
| Preparation Timer | `/staff#timers`, `GET /staff/api/preparation` | Not allowed |
| Manager Analytics | Not allowed | `/manager#analytics`, `GET /manager/analytics` |
| Product Request | Create / see own | Review, approve or reject, then explicitly publish |

## How to try the complete flow

1. Sign in to Student at `/student/auth`; make a demo order. Never enter real payment or sensitive university credentials.
2. Sign in at `/staff/login`. Choose **Enable sound alerts** once to permit a short sound when a *new* order arrives while the page is open. Check `Incoming orders` and **Refresh orders** if the table doesn't show it yet.
3. Set stock quantities and low-stock thresholds in the **Inventory tracker**. Tracked quantities decrease when students place orders. A new order cannot exceed tracked stock. Cancelling a Received order restores tracked stock; cancellation does *not* automatically re-enable a manually sold-out menu item. A zero-stock item can't be manually marked Available.
4. Change order status Received → Preparing → Ready. The **Preparation Timer** records elapsed minutes from the Preparing event. At 15 minutes the card is flagged overdue; polling updates it every 15 seconds.
5. Propose a new dish in **Suggest a new meal**. This creates a private request; it does not publish immediately.
6. Sign in at `/manager/login` and open **Requests**. Review and approve/reject the proposal. Approval creates a disabled draft; **Publish approved product** deliberately makes it available in the student menu.
7. Manager analytics shows demo-only order counts, product popularity, active orders, low-stock count, and observed prep duration. These are not bank-verified revenue figures.

## Security boundaries

Staff alone can edit kitchen stock, change order status, confirm demo counter payments, and create product requests. Manager alone can edit product details/prices/categories, approve/reject proposals, publish approved products, and view analytics. Each endpoint checks the user's role on the server. Session CSRF tokens are required on POST requests. Staff cannot use Manager endpoints and vice versa.

## Local development

```powershell
git switch fix/aut-student-registration
git pull origin fix/aut-student-registration
python -m pytest -q
python app.py
```

Both accounts are created separately via `python setup_account.py`. SQLite tables are migrated additively at startup; use a database backup before trying a new version against important data.

## Limitations

- This is a **prototype**, not a deployed university service.
- Alerts and timers update only while the staff page is open. No push notifications or guaranteed sound when browser tabs are suspended.
- Preparation is measured by recorded status transitions, not live kitchen sensors.
- Stock is optional: products without a tracked quantity can still be ordered. Creating a stock record starts quantity checks. Staff must ensure counts are accurate.
- Analytics use simulated/local order data. No real bank integration.
- Approved proposals are not automatically published; the Manager must explicitly publish them.
- Full cross-browser manual testing is still required even when automated tests pass.

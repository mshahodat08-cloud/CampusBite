# CampusBite — Student Convenience Features

This branch enhances the Student Profile and Full Menu **without replacing the approved AUT homepage layout, burgundy/cobalt/cream palette or locally bundled WebP photography**.

## New features

1. **One-Click Reorder**: Student Profile → My orders → *Reorder these meals*. Items currently available are added to the student's browser cart. Current prices, current stock, and a quantity cap of 8 apply. The student must review the cart and choose a new slot/payment; **no automatic purchase or charging**.
2. **Estimated Waiting Time**: approximate queue-aware range using recipe preparation time and preceding active orders. It is not an accurate live queue prediction or a guaranteed pickup time.
3. **QR Code Pickup**: on a Ready order with confirmed demo/counter/credit payment, the student can open a signed QR valid for up to 10 minutes. Staff can scan it using a browser with a supported `BarcodeDetector` and camera over HTTPS/localhost, or paste the decoded code into the **pickup_code** input. Existing private lookup codes remain usable. The backend validates order ownership encoded in the signature, matching order and payment state, and expires QR tokens automatically. A QR never collects an unpaid order.
4. **Live Order Tracking**: signed-in Student Profile refreshes personal order statuses and estimates every 12 seconds while visible; homepage already supports private-code tracking and notifications.
5. **Smart Search & Filters**: extra Full Menu controls for dietary tags, allergens, product availability, category, ingredients and search text. Food photos and card markup stay as originally approved. Dietary/allergen claims are demo data, not safety-certified.
6. **Budget-Friendly Meals**: Full Menu budget dropdown up to 15k, 20k, 30k or 40k UZS, applying to current menu prices.
7. **Pickup Reminder**: when signed-in students load/poll their order page within 20 minutes before the pickup slot, one reminder is persisted in the existing in-app notification stream. No background scheduler, SMS or push notification; reminders do not fire when the site is closed.
8. **Order Help**: Student Profile form linked to one of their own orders. Staff sees tickets in `/staff#order-help`, replies exactly once, and student gets an in-app notification; Manager sees help tickets read-only.

## Local setup

```powershell
cd C:\Users\user\Downloads\CampusBite_GitHub
git pull origin fix/aut-student-registration
pip install -r requirements.txt
python -m pytest -q
python app.py
```

Browse `http://127.0.0.1:5000`, `/account`, `/staff/login`, and `/manager/login`.

## Security and limitations

- Backend endpoints always scope student order resources by authenticated student ID; staff-only help replies and manager read-only help view are role checked.
- Standard session CSRF tokens required for all state-changing forms.
- QR token cannot be used without a Ready, paid/demonstration-paid order, and expires after 10 minutes. Private lookup codes remain supported as a fallback.
- Stock tracking, live delivery, estimated wait, and staff updates are **local demo** features, not university production integrations.
- The server uses Flask's development server locally. No real payment, campus ID verification, SMS, native push or hosting in this update.
- After checkout from the homepage, use Student Profile to view live details and request a QR when ready.
- Browser camera scanning depends on hardware, permissions and browser support; if unavailable, staff may use a QR-reading device then paste the signed token.
- As with any new UI change, validate on desktop and mobile manually even when backend tests pass.

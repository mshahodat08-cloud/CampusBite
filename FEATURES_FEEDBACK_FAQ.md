# AUT Canteen — Feedback & FAQ extension

Design: the approved hero, menu, pictures, header, profiles and brand styling are unchanged. A support section was added BELOW the existing campus section, before the footer.

## Student
- Seven FAQ answers: login, pickup, cancellation, notifications, demo pricing, allergens, payment.
- Logged-in students can submit a 1–5-star rating with a category: experience, menu, meal suggestion, issue.
- CSRF, rate limit (5 per 5 minutes per student), data validation, max 1,000 characters.
- Data saved to SQLite; receiving a submission generates an account notification.
- Manager replies appear in student account notifications. No email/push delivery is claimed.

## Manager / Staff
- Both operations roles can read feedback. Only managers can reply and send a notification to the original student.
- The reply endpoint enforces manager role server-side. Replies are saved and audited.
- Earlier anonymous legacy feedback is preserved but cannot receive an account reply.

## Limitations
- Demo deployment, payment and food data remain unchanged.
- FAQ content must be checked against confirmed AUT canteen operating policy before a live rollout.
- Still SQLite; no claim of PostgreSQL migration or completed end-to-end Flask test here.

## Run tests
```
python -m pip install -r requirements.txt
python -m pytest -q
```

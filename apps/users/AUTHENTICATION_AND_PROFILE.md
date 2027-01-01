# Users Authentication and Profile API

## Database setup

Apply all database migrations after deployment, including the Simple JWT token blacklist tables:

```powershell
python manage.py migrate
```

## Registration and login

All registration endpoints automatically sign the user in and return an access token, a refresh token, and basic user data. Email verification is not required. Phone users are not created until their OTP is verified.

| Method | Endpoint | Request body |
| --- | --- | --- |
| POST | `/api/users/auth/register/email/` | `{"email":"person@example.com","password":"..."}` |
| POST | `/api/users/auth/login/email/` | `{"email":"person@example.com","password":"..."}` |
| POST | `/api/users/auth/register/phone/request-code/` | `{"phone_number":"09123456789"}` |
| POST | `/api/users/auth/register/phone/verify-code/` | `{"phone_number":"09123456789","code":"123456"}` |
| POST | `/api/users/auth/login/phone/request-code/` | `{"phone_number":"09123456789"}` |
| POST | `/api/users/auth/login/phone/verify-code/` | `{"phone_number":"09123456789","code":"123456"}` |

Email addresses are validated, normalized to lowercase, and unique. Passwords use Django's configured password validators and password hashing; profile updates cannot change account credentials. Use HTTPS for all production requests. `SECURE_SSL_REDIRECT` defaults to enabled when `DEBUG=False`; if TLS ends at a reverse proxy, configure that proxy and Django's deployment settings together.

## Phone OTP behavior

OTP codes contain six digits, expire after five minutes, and allow at most five verification attempts. Only a keyed digest is stored. A new code invalidates the previous unused code. A phone can request a new code once per 60 seconds; request and verification endpoints also have IP rate limits. Unknown and known phone numbers receive the same request response to reduce account discovery. A phone is marked verified only after successful code verification. Existing phone accounts become verified the first time they complete OTP login.

Run `python manage.py cleanup_expired_otps` daily to remove expired OTP records and consumed records older than one day.
Also run `python manage.py flushexpiredtokens` daily to prune expired refresh-token records.

The project has an SMS webhook adapter, but no SMS vendor is configured. Set these values in `.env.local` to enable delivery:

```dotenv
SMS_PROVIDER_URL=https://sms-provider.example/api/messages
SMS_PROVIDER_TOKEN=your-provider-token
```

The HTTPS endpoint must accept `POST` JSON with `phone_number` and `message`, and return a successful HTTP response. When configured, the bearer token is sent in the `Authorization` header. Until this is configured, production code requests return `503`. In development, `DEBUG=True` and `SMS_DEBUG_CODE_ENABLED=True` enable a fallback that returns `debug_code` in the response; never enable this setting in production.

## Tokens, sessions, and logout

Send the access token on protected API requests as `Authorization: JWT <access>`. Access tokens and refresh tokens last seven days. Refresh tokens rotate on use; each replaced refresh token is blacklisted. Refresh and verification endpoints are:

- `POST /api/users/auth/token/refresh/` with `{"refresh":"..."}`
- `POST /api/users/auth/token/verify/` with `{"token":"..."}`

The generic `/api/token/` password login endpoint was removed so phone/password authentication cannot bypass the OTP flow. Refresh is accepted only for an active account and an unchanged password. Tokens issued before this change do not contain the password-revocation claim and must be replaced by signing in again.

Multiple devices may be signed in at once. `GET /api/users/auth/sessions/` lists active sessions and marks the current device. `DELETE /api/users/auth/sessions/{session_id}/` revokes one device. `POST /api/users/auth/logout/` requires the current device's refresh token, checks that it belongs to the authenticated session, then blacklists it. `POST /api/users/auth/logout/all/` blacklists all refresh tokens for that user. The API checks session state and the account's `token_version` on every authenticated request, so either logout endpoint rejects the affected access token immediately. The frontend should clear its locally stored access and refresh tokens after logout.

`POST /api/users/auth/change-password/` requires `current_password` and `new_password`. It validates the new password, revokes all refresh tokens, and invalidates old access tokens immediately. Password recovery uses `POST /api/users/auth/password-reset/request/` and `POST /api/users/auth/password-reset/confirm/`; the request response does not reveal whether the email exists, and a successful reset revokes all sessions. Signed-in users can change their email or phone through `/api/users/auth/change-email/request/`, `/api/users/auth/change-email/confirm/`, `/api/users/auth/change-phone/request/`, and `/api/users/auth/change-phone/confirm/`. The new contact is not saved until its verification token or code is confirmed.

The frontend should store the authentication state only after a successful login/registration response. When the access token expires, request a new pair with the refresh endpoint and retry the protected request once. If refresh fails, clear local tokens and show the login screen. This repository contains the backend API only, so it does not include client-side token storage or navigation code.

## Errors and limits

Authentication errors use English messages, except rate-limit and OTP cooldown responses, which are localized in Persian. Login failures use `401`; inactive accounts use `403`; invalid request data uses `400`; duplicate email uses `409`; OTP attempt exhaustion and rate-limit responses use `429` with `Retry-After` and `X-RateLimit-*` headers; unavailable SMS delivery uses `503`. OTP errors distinguish invalid, expired, missing, and exhausted codes. Email login, registration, and password reset limits use normalized email plus client IP; OTP, refresh, and token verification also have IP-based limits.
For multi-worker production deployments, configure Django's default cache to use a shared backend so IP limits are shared across workers.

## Profile and presence

`PATCH /api/users/update/` accepts profile fields including first/last name, date of birth, province, city, bio, profile picture, gender, and interests. Use `multipart/form-data` for a profile picture. Email, phone number, and verification state can only be changed through their respective verification flows.

Age is recalculated from date of birth and stored when the user is saved. It is read-only through the API. `GET /api/users/profile/` returns the current user's profile.

While the app is active, call `POST /api/users/presence/heartbeat/` every 60 seconds with the access token. The profile and Discover APIs report `is_online=true` when the last heartbeat is within five minutes.

## Profile photos, references, and safety

Use `GET` and multipart `POST /api/users/photos/` to list or add profile photos. Delete one with `DELETE /api/users/photos/{photo_id}/`, and set the primary photo with `POST /api/users/photos/{photo_id}/set-primary/`. The API supports up to ten photos per profile.

Reference data is available from `GET /api/references/provinces/`, `/api/references/cities/?province_id={id}`, and `/api/references/interests/`. Update `city_id`, `province_id`, and `interests` through `PATCH /api/users/update/`; a city must belong to the selected province.

After applying migrations, load the bundled province and city data with `python manage.py load_references`. The command uses the active Django database settings and can be safely rerun to update names or add missing records.

Discover filters are `gender`, `min_age`, `max_age`, `province_id`, `city_id`, and `location`. Every eligible profile is returned, with match score used for ordering. Submit a safety report with `POST /api/reports/`; reports are available to staff in Django admin.

## Notifications and chat history

`GET /api/notifications/?page={n}&is_read={true|false}` lists notification history without consuming it. Use `POST /api/notifications/{id}/read/` or `/api/notifications/read-all/` to mark notifications as read. `POST /api/notifications/unread/read/` remains available to return and mark all unread notifications.

Users can hide a conversation from their own history with `DELETE /api/chat/conversations/{id}/` or hide one message with `DELETE /api/chat/conversations/{id}/messages/{message_id}/`. Attachment URLs are signed and expire after five minutes; clients should treat them as private links.

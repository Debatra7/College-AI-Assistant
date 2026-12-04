# Authentication and authorization

The API uses bearer JWTs for login sessions and role checks. Most protected requests send the token in the HTTP `Authorization` header:

```http
Authorization: Bearer <access-token>
```

The main implementation is in `app/core/security.py`; the login and registration routes are in `app/api/v1/endpoints/auth.py`.

## Registering a student

`POST /api/v1/auth/register` is public. It accepts:

```json
{
  "email": "student@example.edu",
  "full_name": "A Student",
  "password": "a-longer-password",
  "roll_number": "CS-2026-001"
}
```

The API creates a `User` with role `student` and a linked `Student` profile. The email and roll number must not already belong to a user or student profile. Duplicate values return `409 Conflict`.

The schema requires a valid email, a full name of 2-160 characters, a password of 8-128 characters, and a roll number of 1-40 characters. Registration does not allow a caller to choose a different role.

## Logging in

`POST /api/v1/auth/login` uses OAuth2 password-form fields, not JSON. `username` is the account email:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/v1/auth/login" `
  -H "Content-Type: application/x-www-form-urlencoded" `
  --data-urlencode "username=student@example.edu" `
  --data-urlencode "password=a-longer-password"
```

The response contains `access_token` and `token_type` (`bearer`). For normal accounts, the login route finds the user by email and checks the submitted password against its saved hash. Incorrect credentials return `401`.

## Password storage

Passwords are hashed with the Python `bcrypt` library and a randomly generated salt. The original password is not saved. When hashing or verifying, the current helper first encodes the password as UTF-8 and keeps only the first 72 bytes, matching bcrypt's input limit. This limit is in bytes, not necessarily 72 visible characters when a password contains non-ASCII characters.

The request schema accepts up to 128 characters, but the bcrypt byte limit still applies. Applications integrating with this API should not assume that bytes after the first 72 affect password verification.

## JWT contents and validation

Tokens are signed with `HS256` using the configured secret. They contain:

- `sub`: the user's database ID as text for normal users. The environment-configured bootstrap admin uses the subject `admin`.
- `exp`: an expiration timestamp based on `ACCESS_TOKEN_EXPIRE_MINUTES`.

The token is a signed bearer credential, not an encrypted container. Do not put private information in its claims. `get_current_user` decodes the token, loads the corresponding user, and rejects invalid credentials. Normal database users must still be active. A valid but expired JWT returns `401`.

Tokens are stateless: there is no server-side logout or token revocation list. The browser's logout action removes its locally stored token; it does not invalidate a previously copied token.

## Environment-configured admin

The application settings include `ADMIN_EMAIL` and `ADMIN_PASSWORD`. At startup, `app/main.py` calls `ensure_admin`, which creates an active `admin` database user if the configured email is not already present. The login route also compares a submitted username and password with the configured values; on a match it creates a token with subject `admin`. Token resolution calls `ensure_admin` and returns that database user.

Important operational notes:

- Set both values explicitly in a private `.env` file. Do not use example or code defaults on an exposed server.
- The account is created only if that email does not already exist. Changing `.env` does not update the existing database user's stored password.
- The bootstrap admin is an ordinary database user for route authorization and may use the regular database-backed application features.
- Keep the JWT signing secret private and rotate it deliberately; changing it invalidates existing tokens.

## Roles and permissions

The code uses three role strings: `admin`, `staff`, and `student`.

| Role | Current permissions |
|---|---|
| `admin` | Can use admin/staff academic, document, and service-request functions; can also manage users through `/api/v1/users`. |
| `staff` | Can manage departments, courses, student records, enrollments, documents, and service requests. Cannot use `/api/v1/users`. |
| `student` | Can use chat, access the dashboard if a student profile is linked, and work with their own service requests. Cannot access the academic administration or document routes. |

The router applies `require_roles("admin", "staff")` to departments, courses, students, and enrollments. The document router requires the same roles. The users router requires `admin`. Service-request and chat endpoints use more specific ownership checks.

`require_roles` returns `403 Forbidden` when the user's role is not allowed. Missing or invalid authentication is rejected with `401 Unauthorized`.

### Student ownership checks

- Listing service requests filters student results to the student profile linked to the signed-in user.
- Students can create requests only for their own student ID.
- Students cannot view another student's request.
- Only staff/admin can update request statuses.
- Only `pending` or `rejected` requests can be deleted; students may delete only their own.
- Chat sessions belong to their `user_id`. Reading, deleting, or appending to another user's session is rejected.

The dashboard route requires authentication and looks up the current user's linked `Student` profile. If there is no profile, it returns `404`. The route does not separately check that the account's role string is `student`.

## WebSocket authentication

The `/ws/chat` endpoint accepts the JWT in a query parameter:

```text
ws://127.0.0.1:8000/ws/chat?token=<access-token>
```

The server validates the token before accepting the socket. Missing and invalid tokens close the connection with code `1008`. Since URLs can be recorded by proxies and logs, use `wss://` for deployed applications and avoid logging token-bearing URLs.

## Browser token storage

The browser interface stores the access token in `localStorage` under the key `access_token`. It attaches that token to REST calls and includes it in the WebSocket URL. A script running in the page can read local storage, so production deployments should use HTTPS, carefully control third-party scripts, and evaluate whether this storage design meets their security requirements.

## Configuration

Settings are loaded by `app/core/config.py` from environment variables and `.env`. The settings object is cached until the process restarts.

| Setting | Meaning |
|---|---|
| `JWT_SECRET_KEY` (also accepted as `SECRET_KEY`) | JWT signing secret. Replace the development placeholder with a high-entropy secret. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Lifetime of a newly created token; default is 60 minutes. |
| `ADMIN_EMAIL` | Email used for the bootstrap admin; code default is `admin@college.edu`. |
| `ADMIN_PASSWORD` | Password checked for bootstrap admin login; code default is `admin123`. Replace it. |
| `DATABASE_URL` | Database URL used to load users and create the bootstrap account. |

The `.env.example` file provides local values, including a different placeholder admin password. These example values are not production credentials.

## What happens to a protected request

For a normal protected HTTP request, FastAPI follows this sequence:

1. `OAuth2PasswordBearer` reads the `Authorization: Bearer ...` header.
2. `user_from_token` decodes the token with the configured secret and only allows the `HS256` algorithm.
3. It reads the token's `sub` claim. The special subject `admin` resolves through `ensure_admin`; other subjects are converted to a database user ID.
4. The user must exist and, for normal database subjects, must be active.
5. If the route uses `require_roles`, the dependency compares `user.role` to the allowed role list.
6. The endpoint may perform an additional ownership check—for example, whether the current student owns a service request or whether a chat session belongs to the current user.

The user identity in the token is not accepted as a substitute for checking ownership in the database. The chat and service-request endpoints use the resolved database user's ID to scope records.

## Role-by-route summary

| Route group | Admin | Staff | Student | Ownership detail |
|---|---:|---:|---:|---|
| `/api/v1/auth/register`, `/login` | Public | Public | Public | Registration always creates a student account. |
| `/api/v1/auth/me` | Yes | Yes | Yes | Returns the resolved account. |
| `/api/v1/departments`, `/courses`, `/students`, `/enrollments` | Yes | Yes | No | The router protects each group with `require_roles("admin", "staff")`. |
| `/api/v1/documents` | Yes | Yes | No | Document router requires admin or staff. |
| `/api/v1/users` | Yes | No | No | Users router requires admin. |
| `/api/v1/service-requests` | Yes | Yes | Yes | Students are filtered to their own linked profile; only staff/admin can update. |
| `/api/v1/student/dashboard` | Yes, if linked profile | Yes, if linked profile | Yes, if linked profile | Requires a linked student profile, but does not check the role name. |
| `/api/v1/chat` and `/api/v1/chat/sessions` | Yes | Yes | Yes | Sessions and messages are limited to the token owner's user ID. |
| `/ws/chat` | Yes | Yes | Yes | Token is passed in the WebSocket query string. |

This table describes the current server routes, not necessarily every button visible in the browser. The browser may hide UI elements based on role, but the server is responsible for allowing or rejecting each operation.

## Status-code guide

- **401 Unauthorized:** token is missing, malformed, expired, or cannot resolve a valid user. Incorrect login credentials also return 401.
- **403 Forbidden:** the user is authenticated but lacks a required role, attempts an ownership-restricted action, or attempts an unsupported operation.
- **404 Not Found:** an endpoint cannot find the requested record. Chat session access by a different user is also deliberately reported as 404.

The authentication layer itself does not refresh tokens. Clients must log in again after expiry. There is also no server-side token revocation: deleting a user or changing the signing secret can affect future token validation, but there is no dedicated logout API that invalidates a single issued token.

## Account and profile lifecycle

There are two related but distinct records:

- `User` represents credentials, role, and active state.
- `Student` represents a roll number and student-facing information.

Self-registration creates both records and links them. The staff student-management routes can also create a `Student` with no `user_id`, so that record does not automatically have login credentials. The dashboard and student ownership checks find the student row by `Student.user_id`; they do not match by email or roll number.

An admin can create users through `/api/v1/users`, including a user with role `student`, but that endpoint only creates a `User`; it does not create or link a student profile. To use the student dashboard or student-owned service-request features, an account needs a linked `Student` row.

## Practical token handling

For local manual requests, keep the access token in a temporary shell variable or a password manager rather than copying it into committed scripts. Never put it in screenshots, issue reports, or logs. When using a browser, the current client stores it in local storage; clearing browser storage removes it from that browser but does not revoke a copied token.

The WebSocket token-in-query design is convenient for the built-in browser client, but URLs are commonly captured in reverse-proxy access logs and telemetry. A production deployment should ensure TLS is enabled end-to-end and should redact query parameters from logs. A future alternative could authenticate the WebSocket with a first message or a short-lived one-use ticket.

## Configuration aliases and defaults

`Settings` supports both uppercase environment names and selected aliases. In particular, `APP_ENV` and `ENVIRONMENT` map to the environment label, and `JWT_SECRET_KEY` and `SECRET_KEY` map to the signing secret. Settings unknown to the model are ignored. The value in the process environment takes precedence over a same-named value in `.env`.

The development code defaults include `change-this-secret-key`, `admin@college.edu`, and `admin123`. These are unsafe fallback values. A deployment should fail closed through its own startup/configuration checks rather than rely on these defaults; this repository does not currently enforce that check itself.

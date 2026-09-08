# Authentication & Authorization

The system implements stateless authentication using JSON Web Tokens (JWT) and Role-Based Access Control (RBAC) powered by FastAPI dependencies.

---

## 1. Password Security & Hashing

Passwords are never stored in plain text. They are hashed using **bcrypt** in [app/core/security.py](file:///c:/Users/debat/Projects/college-ai-assistant/app/core/security.py). The app truncates password bytes at bcrypt's 72-byte limit before hashing or verification, matching bcrypt behavior explicitly and avoiding backend compatibility failures.

```python
# app/core/security.py
import bcrypt

def hash_password(password: str) -> str:
    return bcrypt.hashpw(_bcrypt_secret(password), bcrypt.gensalt()).decode("utf-8")

def verify_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(_bcrypt_secret(password), hashed_password.encode("utf-8"))
```

---

## 2. JWT Generation & Handling

When a user logs in via `POST /api/v1/auth/login`, an access token is issued using Python-jose (`HS256`):

```python
# app/core/security.py
from datetime import datetime, timedelta, timezone
from jose import jwt
from app.core.config import get_settings

def create_access_token(subject: str) -> str:
    settings = get_settings()
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": subject, "exp": expires}, settings.secret_key, algorithm="HS256")
```

The client includes this token in the HTTP `Authorization` header:
```http
Authorization: Bearer <access_token>
```

---

## 3. Login Endpoint & Bootstrap Admin

The login endpoint supports both database-backed users and a bootstrapped administrative user defined in `.env`:

```python
# app/api/v1/endpoints/auth.py
@router.post("/login", response_model=TokenResponse)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Session = Depends(get_db)):
    settings = get_settings()
    
    # 1. Check if credentials match admin credentials from .env
    if form.username == settings.admin_email and form.password == settings.admin_password:
        return TokenResponse(access_token=create_access_token(ADMIN_USER_ID))
    
    # 2. Normal user authentication from database
    user = db.scalar(select(User).where(User.email == form.username))
    if not user or not verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return TokenResponse(access_token=create_access_token(str(user.id)))
```

---

## 4. Current User Dependency Injection

FastAPI extracts and verifies JWTs using `OAuth2PasswordBearer`:

```python
# app/core/security.py
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def user_from_token(token: str, db: Session) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication credentials"
    )
    try:
        subject = jwt.decode(token, get_settings().secret_key, algorithms=["HS256"]).get("sub")
    except (JWTError, TypeError, ValueError) as exc:
        raise credentials_error from exc
    
    # Handle admin user from .env credentials
    if subject == ADMIN_USER_ID:
        from app.db.admin import ensure_admin
        return ensure_admin(db)

    user = db.get(User, int(subject)) if subject else None
    if not user or not user.is_active:
        raise credentials_error
    return user

def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: Annotated[Session, Depends(get_db)]) -> User:
    return user_from_token(token, db)
```

---

## 5. Role-Based Access Control (RBAC)

The system defines 3 roles:
- **`admin`**: Full administrative access across departments, courses, documents, and users.
- **`staff`**: Can manage student records, enrollments, documents, and process service requests.
- **`student`**: Self-service portal access (view enrolled courses, create service requests, query AI assistant).

Enforcement is declarative using `require_roles`:

```python
# app/core/security.py
def require_roles(*roles: str):
    def dependency(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return dependency
```

### Real Codebase Usage Examples

1. **Protecting an Entire Router** (e.g. Document Uploads & Indexing in [app/api/v1/endpoints/documents.py](file:///c:/Users/debat/Projects/college-ai-assistant/app/api/v1/endpoints/documents.py)):
```python
# app/api/v1/endpoints/documents.py
router = APIRouter(dependencies=[Depends(require_roles("admin", "staff"))])

@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "staff"))
):
    ...
```

2. **Protecting Specific Operations** (e.g. Course Creation):
```python
# app/api/v1/endpoints/courses.py
@router.post("", response_model=CourseRead, dependencies=[Depends(require_roles("admin", "staff"))])
def create_course(payload: CourseCreate, db: Session = Depends(get_db)):
    ...
```

3. **Restricting to Authenticated Current User** (e.g. Chat):
```python
# app/api/v1/endpoints/chat.py
@router.post("", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user_id = None if user.id == 0 else user.id
    return answer_question(db, payload.message, user_id, payload.session_id)
```

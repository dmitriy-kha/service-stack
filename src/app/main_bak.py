import hashlib
import uuid
from datetime import datetime, timedelta

import jwt
from argon2 import PasswordHasher
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, EmailStr

ph = PasswordHasher()

app = FastAPI()

JWT_ACCESS_SECRET = "access-secret"
JWT_REFRESH_SECRET = "refresh-secret"

ACCESS_EXPIRE_MIN = 15
REFRESH_EXPIRE_DAYS = 7

USERS = {}
TASKS = {}
REFRESH_TOKENS = {}

ROLE_LEVEL = {"user": 1, "manager": 2, "admin": 3}


class RegisterModel(BaseModel):
    email: EmailStr
    password: str


class LoginModel(BaseModel):
    email: EmailStr
    password: str


class TaskCreate(BaseModel):
    title: str
    description: str


def hash_token(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


def create_access(user):
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user["role"],
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(minutes=ACCESS_EXPIRE_MIN),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, JWT_ACCESS_SECRET, algorithm="HS256")


def create_refresh(user):
    payload = {
        "sub": user["id"],
        "exp": datetime.utcnow() + timedelta(days=REFRESH_EXPIRE_DAYS),
        "jti": str(uuid.uuid4()),
    }
    token = jwt.encode(payload, JWT_REFRESH_SECRET, algorithm="HS256")

    h = hash_token(token)
    REFRESH_TOKENS.setdefault(user["id"], set()).add(h)

    return token


def get_current_user(request):
    auth = request.headers.get("Authorization")
    if not auth:
        raise HTTPException(401)

    token = auth.split(" ")[1]

    try:
        payload = jwt.decode(token, JWT_ACCESS_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, detail={"code": "TOKEN_EXPIRED"})
    except:
        raise HTTPException(401)

    user = USERS.get(payload["sub"])
    if not user or not user["active"]:
        raise HTTPException(401)

    return user


def require_role(min_role: str):
    def wrapper(user=Depends(get_current_user)):
        if ROLE_LEVEL[user["role"]] < ROLE_LEVEL[min_role]:
            raise HTTPException(403)
        return user

    return wrapper


def owner_or_admin(task, user):
    if task["owner_id"] != user["id"] and user["role"] != "admin":
        raise HTTPException(404)


@app.post("/auth/register")
def register(data: RegisterModel):
    user_id = str(uuid.uuid4())

    USERS[user_id] = {
        "id": user_id,
        "email": data.email,
        "password": ph.hash(data.password),
        "role": "admin",
        "active": True,
    }

    return {"id": user_id}


@app.post("/auth/login")
def login(data: LoginModel, response):
    user = next((u for u in USERS.values() if u["email"] == data.email), None)
    try:
        if not user or not ph.verify(user["password"], data.password):
            raise HTTPException(401)
    except Exception:
        raise HTTPException(401)

    access = create_access(user)
    refresh = create_refresh(user)

    response.set_cookie("refreshToken", refresh, httponly=True, path="/auth/refresh")

    return {"accessToken": access}


@app.post("/auth/refresh")
def refresh(request, response):
    token = request.cookies.get("refreshToken")
    if not token:
        raise HTTPException(401)

    try:
        payload = jwt.decode(token, JWT_REFRESH_SECRET, algorithms=["HS256"])
    except:
        raise HTTPException(401)

    user_id = payload["sub"]
    user = USERS.get(user_id)

    if not user:
        raise HTTPException(401)

    h = hash_token(token)

    if h not in REFRESH_TOKENS.get(user_id, set()):
        REFRESH_TOKENS[user_id] = set()
        raise HTTPException(401)

    REFRESH_TOKENS[user_id].remove(h)

    new_refresh = create_refresh(user)
    new_access = create_access(user)

    response.set_cookie(
        "refreshToken", new_refresh, httponly=True, path="/auth/refresh"
    )

    return {"accessToken": new_access}


@app.post("/auth/logout")
def logout(request):
    token = request.cookies.get("refreshToken")
    if not token:
        return

    payload = jwt.decode(token, JWT_REFRESH_SECRET, algorithms=["HS256"])
    user_id = payload["sub"]

    h = hash_token(token)
    REFRESH_TOKENS.get(user_id, set()).discard(h)

    return {"ok": True}


@app.get("/auth/me")
def me(user=Depends(get_current_user)):
    return user


@app.get("/api/tasks")
def get_tasks(user=Depends(get_current_user)):
    if user["role"] == "user":
        return [t for t in TASKS.values() if t["owner_id"] == user["id"]]
    return list(TASKS.values())


@app.post("/api/tasks")
def create_task(data: TaskCreate, user=Depends(get_current_user)):
    task_id = str(uuid.uuid4())

    TASKS[task_id] = {
        "id": task_id,
        "title": data.title,
        "description": data.description,
        "status": "new",
        "owner_id": user["id"],
    }

    return TASKS[task_id]


@app.patch("/api/tasks/{task_id}")
def update_task(task_id: str, data: TaskCreate, user=Depends(get_current_user)):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(404)

    owner_or_admin(task, user)

    task["title"] = data.title
    task["description"] = data.description

    return task


@app.patch("/api/tasks/{task_id}/status")
def change_status(
    task_id: str, status_value: str, user=Depends(require_role("manager"))
):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(404)

    task["status"] = status_value
    return task


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: str, user=Depends(get_current_user)):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(404)

    if task["owner_id"] != user["id"] and user["role"] != "admin":
        raise HTTPException(403)

    del TASKS[task_id]
    return {"deleted": True}


@app.get("/api/users")
def get_users(user=Depends(require_role("manager"))):
    return list(USERS.values())


@app.patch("/api/users/{user_id}/role")
def change_role(user_id: str, role: str, user=Depends(require_role("admin"))):
    target = USERS.get(user_id)
    if not target:
        raise HTTPException(404)

    target["role"] = role
    REFRESH_TOKENS[user_id] = set()

    return target


@app.patch("/api/users/{user_id}/deactivate")
def deactivate(user_id: str, user=Depends(require_role("admin"))):
    target = USERS.get(user_id)
    if not target:
        raise HTTPException(404)

    target["active"] = False
    REFRESH_TOKENS[user_id] = set()

    return {"ok": True}

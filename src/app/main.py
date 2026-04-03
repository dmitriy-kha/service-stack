from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Annotated

import jwt
from fastapi import Cookie, Depends, FastAPI, HTTPException, Response, Security, status
from fastapi.security import (
    OAuth2PasswordBearer,
    OAuth2PasswordRequestForm,
    SecurityScopes,
)
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from pydantic import BaseModel, ValidationError

# Cross-Site Scripting (XSS)

# LocalStorage
# SessionStorage
# Cookies

# from pwdlib import PasswordHash
# passe = PasswordHash.recommended()
# print(passe.hash("qwerty"))

SECRET_KEY = "f387f950561991793181fa4b16d39a27544b39e6984e5d72fbb62d85b15eacc1"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

fake_users_db = {
    "dmitriy": {
        "username": "dmitriy",
        "full_name": "Dmitry Kha",
        "email": "dmitriy@example.com",
        "hashed_password": "$argon2id$v=19$m=65536,t=3,p=4$GmtNBNOAUiXJAyzWjI6Ljg$2x8ec/smPm+nDtzlM8E2PHeik2yUxNGTfm2FwA/yIjw",
        "disabled": False,
    },
    "refilstx": {
        "username": "refilstx",
        "full_name": "Refilstx",
        "email": "refilstx@example.com",
        "hashed_password": "$argon2id$v=19$m=65536,t=3,p=4$GmtNBNOAUiXJAyzWjI6Ljg$2x8ec/smPm+nDtzlM8E2PHeik2yUxNGTfm2FwA/yIjw",
        "disabled": True,
    },
}


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: str
    scopes: list[str] = []


class User(BaseModel):
    username: str
    email: str | None = None
    full_name: str | None = None
    disabled: bool | None = None


class UserInDB(User):
    hashed_password: str


class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class TaskCreate(BaseModel):
    title: str
    description: str | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


class TaskOut(BaseModel):
    id: int
    title: str
    description: str | None
    status: TaskStatus
    owner: str


tasks_db: dict[int, TaskOut] = {}
task_id_counter = 1

password_hash = PasswordHash.recommended()

DUMMY_HASH = password_hash.hash("dummypassword")

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="token",
    scopes={
        "me": "Current user info",
        "items": "Read items",
        "user": "Role user",
        "manager": "Role manager",
        "admin": "Role admin",
    },
)

app = FastAPI()


def verify_password(plain_password, hashed_password):
    return password_hash.verify(plain_password, hashed_password)


def get_password_hash(password):
    return password_hash.hash(password)


################################################################


def get_user(db, username: str):
    if username in db:
        user_dict = db[username]
        return UserInDB(**user_dict)


def authenticate_user(fake_db, username: str, password: str):
    user = get_user(fake_db, username)
    if not user:
        verify_password(password, DUMMY_HASH)
        return False
    if not verify_password(password, user.hashed_password):
        return False
    return user


def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


async def get_current_user(
    security_scopes: SecurityScopes, token: Annotated[str, Depends(oauth2_scheme)]
):
    if security_scopes.scopes:
        authenticate_value = f'Bearer scope="{security_scopes.scope_str}"'
    else:
        authenticate_value = "Bearer"
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": authenticate_value},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            raise credentials_exception
        scope: str = payload.get("scope", "")
        token_scopes = scope.split(" ")
        token_data = TokenData(username=username, scopes=token_scopes)
    except InvalidTokenError, ValidationError:
        raise credentials_exception
    user = get_user(fake_users_db, username=token_data.username)
    if user is None:
        raise credentials_exception
    for scope in security_scopes.scopes:
        if scope not in token_data.scopes:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not enough permissions",
                headers={"WWW-Authenticate": authenticate_value},
            )
    return user


async def get_current_active_user(
    current_user: Annotated[User, Security(get_current_user, scopes=["me"])],
):
    if current_user.disabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Incative user"
        )
    return current_user


@app.post("/token")
async def login(
    response: Response, form_data: Annotated[OAuth2PasswordRequestForm, Depends()]
) -> Token:
    user = authenticate_user(fake_users_db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect username or password",
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "scope": " ".join(form_data.scopes)},
        expires_delta=access_token_expires,
    )
    # response.set_cookie(key="access_token", value=access_token, httponly=True)
    return Token(access_token=access_token, token_type="bearer")


# Зависимость Secure можно объявить и через декоратор
# @app.get(
#     "/users/me/",
#     dependencies=[Security(get_current_active_user, scopes=["me"])],
# )
@app.get("/users/me")
async def read_users_me(
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    return current_user


@app.get("/users/me/items/")
async def read_own_items(  # Security(подкласс Annotated) ~ Depends + scopes
    current_user: Annotated[User, Security(get_current_active_user, scopes=["items"])],
):
    return [{"item_id": "Foo", "owner": current_user.username}]


@app.get("/status/")
async def read_system_status(current_user: Annotated[User, Depends(get_current_user)]):
    return {"status": "ok"}


################################################################


async def get_user_actual_scopes(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> list[str]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("scope", "").split(" ")
    except Exception:
        return []


@app.get("/api/tasks", response_model=list[TaskOut])
async def get_tasks(
    current_user: Annotated[User, Security(get_current_active_user, scopes=["user"])],
    scopes: Annotated[list[str], Depends(get_user_actual_scopes)],
):
    if "manager" in scopes or "admin" in scopes:
        return list(tasks_db.values())
    return [task for task in tasks_db.values() if task.owner == current_user.username]


@app.post("/api/tasks", response_model=TaskOut)
async def create_task(
    task_in: TaskCreate,
    current_user: Annotated[User, Security(get_current_active_user, scopes=["user"])],
):
    global task_id_counter
    new_task = TaskOut(
        id=task_id_counter,
        title=task_in.title,
        description=task_in.description,
        status=TaskStatus.TODO,
        owner=current_user.username,
    )
    tasks_db[task_id_counter] = new_task
    task_id_counter += 1
    return new_task


@app.patch("/api/tasks/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: int,
    task_update: TaskUpdate,
    current_user: Annotated[User, Security(get_current_active_user, scopes=["user"])],
    scopes: Annotated[list[str], Depends(get_user_actual_scopes)],
):
    if task_id not in tasks_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )
    task = tasks_db[task_id]
    is_privileged = "manager" in scopes or "admin" in scopes
    if task.owner != current_user.username and not is_privileged:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions"
        )
    if task_update.title is not None:
        task.title = task_update.title
    if task_update.description is not None:
        task.description = task_update.description

    return task


@app.patch("/api/tasks/{task_id}/status", response_model=TaskOut)
async def update_task_status(
    task_id: int,
    status_update: TaskStatusUpdate,
    current_user: Annotated[
        User, Security(get_current_active_user, scopes=["manager"])
    ],
):
    if task_id not in tasks_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )
    task = tasks_db[task_id]
    task.status = status_update.status
    return task


@app.delete("/api/tasks/{task_id}")
async def delete_task(
    task_id: int,
    current_user: Annotated[User, Security(get_current_active_user, scopes=["user"])],
    scopes: Annotated[list[str], Depends(get_user_actual_scopes)],
):
    if task_id not in tasks_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Task not found"
        )

    task = tasks_db[task_id]
    if task.owner != current_user.username and "admin" not in scopes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions to delete this task",
        )
    del tasks_db[task_id]
    return {"detail": "Task deleted successfully"}


@app.get("/api/users", response_model=list[User])
async def read_users(
    current_user: Annotated[
        User, Security(get_current_active_user, scopes=["manager"])
    ],
):

    return [User(**user_data) for user_data in fake_users_db.values()]


################################################################


@app.get("/items")
async def read_items(token: Annotated[str, Depends(oauth2_scheme)]):
    return {"token": token}


# @app.post("/auth/register/")


# @app.post("/auth/login/")


# @app.post("/auth/refresh/")


# @app.post("/auth/logout/")


# @app.get(
#     "/api/v1/login",
#     response_model=LoginResponseModel,
#     status_code=status.HTTP_200_OK,
# )
# def login():
#     return LoginResponseModel(
#         access_token="access_token",
#         refresh_token="refresh_token",
#     )


# class Item(BaseModel):
#     name: str
#     description: str


@app.get("/")
def root():
    return {"Hello": "Hi"}


# @app.get("/hello")
# def hello():
#     return {"HI": "HI"}


# class Item(BaseModel):
#     name: str
#     description: str | None = None

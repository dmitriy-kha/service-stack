FROM ghcr.io/astral-sh/uv:trixie-slim

RUN apt update && apt upgrade && apt install -y curl

WORKDIR /venv/

ENV UV_NO_DEV=1
ENV UV_LOCKED=1

COPY pyproject.toml uv.lock /venv/

RUN uv sync --locked

ENV PATH="/venv/.venv/bin:$PATH"

WORKDIR /app/

# COPY /src/app/ /app/

CMD ["uvicorn", "main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"]
# CMD ["uvicorn", "main:app", "--reload", "--reload-dir", "/app", "--host", "0.0.0.0", "--port", "8000"]
# CMD ["jupyter", "lab", "--ip=0.0.0.0", "--port=8888", "--no-browser", "--allow-root", "--ServerApp.token=''", "--ServerApp.password=''"]
# &# \
#     uvicorn main:app --host 0.0.0.0 --port 8080

# CMD ["ls", "-la"]

# CMD ls -la
# CMD ["ls", "./entry.sh"]
# CMD ["fastapi", "run", "app/main.py", "--port", "8080"]

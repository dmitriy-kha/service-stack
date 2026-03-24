FROM python:3.14-slim

WORKDIR /working

# Установка curl
RUN apt update && apt upgrade && apt install -y curl


COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade -r requirements.txt

# COPY ./docker/entry.sh /entry.sh
# RUN chmod +x /entry.sh

COPY src/app/ ./app
WORKDIR /working/app
RUN chmod +x entry.sh


CMD jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --allow-root --ServerApp.token='' --ServerApp.password='' & \
    uvicorn main:app --host 0.0.0.0 --port 8080


# CMD ls -la
# CMD ["ls", "./entry.sh"]
# CMD ["fastapi", "run", "app/main.py", "--port", "8080"]

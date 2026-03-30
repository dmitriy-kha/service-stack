100** app
10011 - backend
10012 - jupyter

100** DB access
10021 - adminer
10022 - mongo-exspress


### docker compose
```sh
docker compose -f docker-compose.dev.yml up --build -d
docker compose -f docker-compose.dev.yml stop
docker compose -f docker-compose.dev.yml rm -v
docker compose -f docker-compose.dev.yml down -v

# uv
docker build -t myimage -f docker/back-uv.Dockerfile .
docker run --rm --name myimage -d -p 8000:8000 myimage
docker run --rm --name myimage -d -p 8000:8000 -it myimage bash
```

#### containter access, logs
```sh
docker exec -it some-mongo {bash, sh}
docker logs some-mongo 
```

### uv
```sh
uv init
uv add
uv remove
# обновить пакет
uv lock --upgrade-package requests


uv python install 3.12
uv python list
uv python pin
uv run --python 3.12 main.py


# только пакеты указанные в файле
pip sync requirements.txt



```

### git
```sh
git checkout -b brance-name
git remote -v
git commit -S -m ""
git log --graph


git fetch -p # удаляет ссылки на несуществующие ветки в удаленном
git branch -r # ветки в удаленных
git push repo --delete branch # удаление ветки в удаленном


git rm -r --cached src/app/.ipynb_checkpoints/
git restore --staged .
```

### mongosh
```sh
docker exec -it container-name mongosh -u root -p example
# Current Mongosh Log ID:	69abf0071a624bc1778563b0
# Connecting to:		mongodb://127.0.0.1:27017/?directConnection=true&serverSelectionTimeoutMS=2000&appName=mongosh+2.7.0
# Using MongoDB:		undefined
# Using Mongosh:		2.7.0
# test>
help
show databases

# Set
rs.initiate({
  _id: "rs0",
  members: [
    { _id: 0, host: "mongo1:27017" },
    { _id: 1, host: "mongo2:27017" },
    { _id: 2, host: "mongo3:27017" }
  ]
})
```

### alembic
```sh
alembic init alembic

alembic revision --autogenerate -m "initial"
alembic upgrade head
```

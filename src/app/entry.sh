#!/bin/sh

jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --allow-root --ServerApp.token='' --ServerApp.password='' &

exec fastapi run main.py --port 8080

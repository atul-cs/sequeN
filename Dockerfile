FROM python:3.13-slim

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pytest

RUN useradd -m sandbox

WORKDIR /workspace 

USER sandbox
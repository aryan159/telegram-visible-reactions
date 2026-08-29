.PHONY: install test lint run migrate up down

install:
	pip install -e '.[dev]'

test:
	pytest -q

lint:
	ruff check .

migrate:
	alembic upgrade head

run:
	visible-reactions

up:
	docker compose up -d --build

down:
	docker compose down

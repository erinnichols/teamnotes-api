.PHONY: up down test migrate makemigrations shell superuser logs

up:
	docker compose up --build -d

down:
	docker compose down

test:
	docker compose run --rm --build web pytest $(ARGS)

migrate:
	docker compose run --rm web python manage.py migrate

makemigrations:
	docker compose run --rm web python manage.py makemigrations

shell:
	docker compose run --rm web python manage.py shell

superuser:
	docker compose run --rm web python manage.py createsuperuser

logs:
	docker compose logs -f web

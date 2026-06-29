.PHONY: dev runserver tailwind-watch migrate test lint typecheck format

PORT ?= 9000

dev:
	make -j2 runserver tailwind-watch PORT=$(PORT)

runserver:
	.venv/bin/python manage.py runserver $(PORT)

tailwind-watch:
	cd theme/static_src && mise exec -- npm run watch

migrate:
	.venv/bin/python manage.py makemigrations
	.venv/bin/python manage.py migrate

test:
	.venv/bin/pytest portfolio/tests.py -v

lint:
	.venv/bin/pylint portfolio/ --django-settings-module=config.settings

typecheck:
	.venv/bin/mypy portfolio/ --ignore-missing-imports

format:
	.venv/bin/black portfolio/ config/

check: format lint typecheck test

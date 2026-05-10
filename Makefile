.PHONY: up down logs clean ps

up:
	docker-compose up -d --build

down:
	docker-compose down

logs:
	docker-compose logs -f

clean:
	docker-compose down -v

ps:
	docker-compose ps

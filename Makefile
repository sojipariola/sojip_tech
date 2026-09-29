.PHONY: dev down logs migrate migration seed test lint clean pdf-all \
        prod-up prod-down prod-logs prod-ps prod-bootstrap backup-now backup-verify legal-check smoke

dev:
	docker compose -f docker-compose.dev.yml up --build

down:
	docker compose -f docker-compose.dev.yml down

logs:
	docker compose -f docker-compose.dev.yml logs -f

migrate:
	docker compose -f docker-compose.dev.yml exec backend alembic upgrade head

migration:
	@read -p "Migration name: " name; \
	docker compose -f docker-compose.dev.yml exec backend \
	  alembic revision --autogenerate -m "$$name"

seed:
	docker compose -f docker-compose.dev.yml exec backend python -m app.utils.seed

# Runs against its OWN auto-created database (sojip_db_test) and Redis database 15 —
# never your dev data. tests/conftest.py enforces this.
test:
	docker compose -f docker-compose.dev.yml exec backend pytest -v

lint:
	docker compose -f docker-compose.dev.yml exec backend ruff check .
	docker compose -f docker-compose.dev.yml exec frontend npm run lint

clean:
	docker compose -f docker-compose.dev.yml down -v
	rm -rf frontend/node_modules frontend/.next
	find backend -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

pdf-all:
	@mkdir -p docs/pdf
	pandoc README.md -o docs/pdf/SOJIP-README.pdf \
	  --toc --toc-depth=3 --number-sections \
	  -V geometry:margin=1in -V fontsize=11pt -V colorlinks=true
	pandoc docs/architecture/system-design.md \
	  -o docs/pdf/SOJIP-System-Design.pdf \
	  --toc --toc-depth=3 --number-sections \
	  -V geometry:margin=1in -V fontsize=11pt -V colorlinks=true
	@echo "✓ PDFs generated in docs/pdf/"

# ── Production (see docs/DEPLOYMENT.md) ─────────────────────
PROD = docker compose -f docker-compose.prod.yml --env-file .env.production

prod-up:          ## build and (re)start; migrations run automatically first
	$(PROD) up -d --build

prod-down:
	$(PROD) down

prod-logs:
	$(PROD) logs -f --tail=100

prod-ps:          ## service status incl. health (the backup service goes unhealthy if backups stop)
	$(PROD) ps

# First deploy only: create the plans, then the platform/institution admin accounts.
#   PLATFORM_SEED_PASSWORD='a-strong-password' make prod-bootstrap
prod-bootstrap:
	@test -n "$$PLATFORM_SEED_PASSWORD" || { echo "Set PLATFORM_SEED_PASSWORD first (see docs/DEPLOYMENT.md)"; exit 1; }
	$(PROD) run --rm migrate python -m app.utils.seed_plans
	$(PROD) run --rm -e PLATFORM_SEED_PASSWORD migrate python -m app.utils.seed_platform

backup-now:       ## take a backup immediately, then prove it restores
	$(PROD) exec backup sh /scripts/backup.sh
	$(PROD) exec backup sh /scripts/verify-backup.sh

backup-verify:    ## restore drill on the newest backup
	$(PROD) exec backup sh /scripts/verify-backup.sh

legal-check:      ## BEFORE LAUNCH: fails while the Terms/Privacy pages are still a draft
	cd frontend && npm run -s check:legal -- --strict

smoke:            ## read-only checks of a DEPLOYED site:  make smoke URL=https://yourdomain [STRICT=1]
	@test -n "$(URL)" || { echo "usage: make smoke URL=https://yourdomain [STRICT=1]"; exit 1; }
	sh scripts/smoke-test.sh $(URL) $(if $(STRICT),--strict-legal,)

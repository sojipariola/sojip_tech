The commands below follow the dev setup in docker-compose.dev.yml and the seed order from earlier in the project. I didn't re-run the whole seed sequence on a fresh install this session. I did verify the base seed, the plans seed and all 22 migrations on empty databases.

### Run it locally
```bash
unzip sojip.zip && cd sojip

# 1. Environment file (the dev compose file requires it)
cp .env.example .env

# 2. Build and start everything (leave this running; it also starts Ollama)
make dev
```


### In a second terminal:

```bash
# 3. Create the database tables (22 migrations)
make migrate

# 4. Load the demo data, in this order
docker compose -f docker-compose.dev.yml exec backend python -m app.utils.seed
docker compose -f docker-compose.dev.yml exec backend python -m app.utils.seed_demo_projects
docker compose -f docker-compose.dev.yml exec backend python -m app.utils.seed_resources
docker compose -f docker-compose.dev.yml exec backend python -m app.utils.seed_alpha_robotics_students
docker compose -f docker-compose.dev.yml exec backend python -m app.utils.seed_admins
docker compose -f docker-compose.dev.yml exec backend python -m app.utils.seed_more_projects
docker compose -f docker-compose.dev.yml exec backend python -m app.utils.seed_platform   # run last
```
- seed_platform only refuses the default password when ENVIRONMENT=production, so in dev you can leave PLATFORM_SEED_PASSWORD unset and it uses Admin123!.

### Optional, for the AI mentor (about 5GB download, and slow on CPU):

```bash
docker compose -f docker-compose.dev.yml exec ollama ollama pull qwen3:8b
```
# Tests and lint:

```bash
make test
make lint
```
# Where things are
	
Site	http://localhost:3001
API	http://localhost:8020/api/v1 (API docs at /docs, dev only)
Postgres	localhost:5434, user sojip_user, password sojip_pass, database sojip_db
Redis	localhost:6381
Logins

The login form asks for an institution (the tenant code) as well as email and password.

Institution code	Email				Password	Role
sojip			admin@sojip.com			Admin123!	Admin, and the only platform admin (sees the Platform console)
sojip			teacher@sojip.com		Admin123!	Teacher
sojip			innovator@sojip.com		Admin123!	Innovator (good for testing)
gamma			admin@gamma.co.uk		Admin123!	Admin, invite-only institution
alpha			teacher@alpha.edu		password123	Teacher
alpha			admin@alpha.edu			Admin123!	Admin
alpha			peer1@alpha.edu, 		password123	Students (peer reviews)
			peer2@alpha.edu, peer3@alpha.edu
alpha			oyemipariola@gmail.com, 	Student123	Robotics students
			johno04379@gmail.com, joyomopariola12@gmail.com, janeomopariola@gmail.com
beta			admin@beta.io			Admin123!	Admin
beta			innovator@beta.io		password123	Innovator

Things you'll notice
Password-reset and email-change links aren't emailed in dev, because SMTP_HOST is empty. They're printed in the backend log instead:
bash
  docker compose -f docker-compose.dev.yml logs -f backend
Registration now requires ticking the Terms and Privacy checkbox. Only open institutions appear in the picker.
Legal pages (/terms, /privacy, /contact) show a yellow "Draft" banner until you fill in frontend/src/lib/legal.ts. That is intentional.
Reset the database (this deletes everything): make clean, then repeat steps 2 to 4.

Which institutions accept self-registration depends on your seeds. The gamma institution is invite-only by design, so its admin creates accounts from the People page.















A few notes on what's inside:

node_modules is excluded to keep the archive small (1.1 MB vs. 576 MB) — run npm install in frontend/ after extracting.
No .env files were in the working copy, so none are in the zip — you'll need to drop your existing one back in (or copy from .env.example).
The new Alembic migration (7a2c6e9f1b3d_add_topic_to_teacher_notes.py) hasn't been applied to your real dev/prod database yet — run make migrate (or alembic upgrade head) after deploying this.
Once migrated, run the import for whichever tenants need the curriculum:
  docker compose -f docker-compose.dev.yml exec backend \
      python -m app.utils.seed_bootcamp_notes --tenant alpha

(swap alpha for beta, gamma, sojip, etc. as admin@sojip.com decides.)




# 1. Check who owns it
ls -la ~/sojip/frontend

# 2. If it's owned by root (or anyone but you), reclaim it
sudo chown -R $(whoami):$(whoami) ~/sojip

# 3. If a node_modules folder already exists from a previous run, remove it first
rm -rf ~/sojip/frontend/node_modules

# 4. Retry
cd ~/sojip/frontend
npm install




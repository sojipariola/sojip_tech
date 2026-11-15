# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reportlab.lib.units import inch
from sojip_pdf_kit import DocBuilder, pdf_path

d = DocBuilder()

d.cover(
    "Docker &amp; Orchestration",
    "Docker, Kubernetes, and systemd &mdash; from one container to a fleet that heals itself",
    ["Teacher's Note &middot; Technical Curriculum", "Basics &middot; Intermediate &middot; Advanced"],
)

# ============================================================ BASICS
d.level_banner("Basics", "Package an app so it runs the same way everywhere.")
d.h1("Docker: Why It Exists")
d.p("&ldquo;Works on my machine&rdquo; happens because your machine has a specific OS, Python "
    "version, and set of installed libraries that the next machine doesn't. A Docker "
    "<b>image</b> packages your app plus everything it needs to run into one artifact that "
    "behaves identically anywhere Docker runs.")
d.h2("Your First Dockerfile")
d.code(
    "FROM python:3.11-slim\n"
    "WORKDIR /app\n"
    "COPY requirements.txt .\n"
    "RUN pip install --no-cache-dir -r requirements.txt\n"
    "COPY . .\n"
    "CMD [\"uvicorn\", \"main:app\", \"--host\", \"0.0.0.0\", \"--port\", \"8000\"]",
    "Dockerfile",
)
d.code(
    "docker build -t my-api .\n"
    "docker run -p 8000:8000 my-api"
)
d.p("Each instruction in a Dockerfile creates a cached <b>layer</b>. Docker only re-runs a step "
    "(and everything after it) if that step or anything it depends on changed &mdash; which is "
    "why <font face='Courier'>COPY requirements.txt</font> happens before "
    "<font face='Courier'>COPY . .</font>: your dependencies change far less often than your "
    "code, so this ordering keeps the slow "
    "<font face='Courier'>pip install</font> layer cached across most rebuilds.")

d.h1("docker-compose: Running Several Containers Together")
d.code(
    "# docker-compose.yml\n"
    "services:\n"
    "  api:\n"
    "    build: .\n"
    "    ports:\n"
    "      - \"8000:8000\"\n"
    "    environment:\n"
    "      - DATABASE_URL=postgresql://user:pass@db:5432/app\n"
    "  db:\n"
    "    image: postgres:16\n"
    "    environment:\n"
    "      POSTGRES_PASSWORD: pass",
)
d.code("docker compose up --build")
d.p("Inside the compose network, <font face='Courier'>api</font> reaches the database at the "
    "hostname <font face='Courier'>db</font> &mdash; Docker's internal DNS resolves service names "
    "to the right container automatically.")

d.exercise(
    "Containerize a small API",
    "Take any small FastAPI or Flask app, write a Dockerfile for it, and run it with "
    "<font face='Courier'>docker build</font> + <font face='Courier'>docker run</font>. Then add "
    "a Postgres service via compose and connect your app to it using the service name as the "
    "hostname.",
)

d.page_break()

# ============================================================ INTERMEDIATE
d.level_banner("Intermediate", "Smaller images, healthchecks, and your first systemd service.")
d.h1("Multi-Stage Builds")
d.code(
    "# Stage 1: build\n"
    "FROM node:20 AS builder\n"
    "WORKDIR /app\n"
    "COPY package*.json ./\n"
    "RUN npm install\n"
    "COPY . .\n"
    "RUN npm run build\n\n"
    "# Stage 2: run — only the build output ships, not the whole node_modules dev tree\n"
    "FROM nginx:alpine\n"
    "COPY --from=builder /app/dist /usr/share/nginx/html"
)
d.p("The final image contains only what stage 2 explicitly copies in &mdash; the build tools, "
    "source files, and dev dependencies from stage 1 never make it into the shipped image.")

d.h1("Healthchecks")
d.code(
    "healthcheck:\n"
    "  test: [\"CMD\", \"curl\", \"-f\", \"http://localhost:8000/health\"]\n"
    "  interval: 10s\n"
    "  timeout: 5s\n"
    "  retries: 5",
    "in docker-compose.yml, under a service",
)
d.callout("<b>This is not optional in practice:</b> a container that's &ldquo;running&rdquo; but "
          "whose app has deadlocked internally looks identical to Docker as a healthy one, "
          "without a healthcheck. Anything depending on that service (a compose "
          "<font face='Courier'>depends_on: condition: service_healthy</font>, or an "
          "orchestrator) needs a real answer to &ldquo;can this actually serve a request right now?&rdquo;")

d.p("The check runs <i>inside</i> the container, so the program it calls has to exist there. "
    "<font face='Courier'>python:3.11-slim</font> does not ship <font face='Courier'>curl</font>, "
    "and a healthcheck that cannot run reports the service unhealthy forever. Install it in the "
    "Dockerfile (<font face='Courier'>RUN apt-get update &amp;&amp; apt-get install -y "
    "--no-install-recommends curl</font>) or call something already there, such as Python's own "
    "<font face='Courier'>urllib</font>.")

d.h1("Named Volumes: Data That Outlives the Container")
d.code(
    "services:\n"
    "  db:\n"
    "    image: postgres:16\n"
    "    volumes:\n"
    "      - pgdata:/var/lib/postgresql/data\n\n"
    "volumes:\n"
    "  pgdata:"
)
d.p("A container's own filesystem is thrown away when it's removed. A named volume is storage "
    "Docker manages independently &mdash; the database survives <font face='Courier'>docker "
    "compose down</font> and re-attaches on the next <font face='Courier'>up</font>.")

d.h1("systemd: Keeping a Process Alive on a Real Machine")
d.p("Not everything runs in a container. On a bare Linux box (a Raspberry Pi, a VPS), systemd is "
    "what starts your process on boot, restarts it if it crashes, and gives you logs.")
d.code(
    "# /etc/systemd/system/my-api.service\n"
    "[Unit]\n"
    "Description=My API\n"
    "After=network.target\n\n"
    "[Service]\n"
    "ExecStart=/usr/bin/python3 /opt/my-api/main.py\n"
    "Restart=on-failure\n"
    "User=api\n\n"
    "[Install]\n"
    "WantedBy=multi-user.target",
)
d.code(
    "sudo systemctl daemon-reload\n"
    "sudo systemctl enable --now my-api\n"
    "sudo systemctl status my-api\n"
    "journalctl -u my-api -f    # follow its logs live"
)
d.exercise(
    "A resilient local service",
    "Add a healthcheck to your docker-compose API service and a named volume to its database. "
    "Separately, write a systemd unit file for any small Python script, install it, and kill the "
    "process manually to confirm <font face='Courier'>Restart=on-failure</font> actually brings "
    "it back.",
)

d.page_break()

# ============================================================ ADVANCED
d.level_banner("Advanced", "Kubernetes: the same ideas, running across a fleet.")
d.h1("Why Kubernetes, and When Not To Bother")
d.p("Kubernetes solves problems docker-compose can't: running across many machines, "
    "automatically restarting failed containers, rolling out new versions with zero downtime, "
    "and scaling a service up or down based on load. It also brings real operational complexity. "
    "For one app on one server, systemd or docker-compose is the right answer &mdash; reach for "
    "Kubernetes once you have multiple services that need to survive a single machine dying.")

d.h1("The Core Objects")
d.code(
    "# deployment.yaml — declares how many copies of your app should be running\n"
    "apiVersion: apps/v1\n"
    "kind: Deployment\n"
    "metadata:\n"
    "  name: my-api\n"
    "spec:\n"
    "  replicas: 3\n"
    "  selector:\n"
    "    matchLabels: { app: my-api }\n"
    "  template:\n"
    "    metadata:\n"
    "      labels: { app: my-api }\n"
    "    spec:\n"
    "      containers:\n"
    "        - name: my-api\n"
    "          image: my-registry/my-api:1.2.0\n"
    "          ports: [{ containerPort: 8000 }]\n"
    "          livenessProbe:            # is it stuck? if not: restart it\n"
    "            httpGet: { path: /health, port: 8000 }\n"
    "            periodSeconds: 10\n"
    "          readinessProbe:           # can it serve right now? if not: no traffic\n"
    "            httpGet: { path: /ready, port: 8000 }\n"
    "            periodSeconds: 5",
)
d.code(
    "# service.yaml — a stable network identity in front of the (changing) pods\n"
    "apiVersion: v1\n"
    "kind: Service\n"
    "metadata:\n"
    "  name: my-api\n"
    "spec:\n"
    "  selector: { app: my-api }\n"
    "  ports: [{ port: 80, targetPort: 8000 }]"
)
d.p("A <b>Pod</b> is one or more containers deployed together. A <b>Deployment</b> keeps a "
    "declared number of pod replicas running, replacing any that die. A <b>Service</b> gives "
    "those pods one stable address, since individual pods come and go as they're rescheduled.")

d.h1("Rolling Updates")
d.code(
    "kubectl apply -f deployment.yaml   # after bumping the image tag\n"
    "kubectl rollout status deployment/my-api\n"
    "kubectl rollout undo deployment/my-api   # instant rollback if it's broken"
)
d.p("Two different probes, two different jobs &mdash; mixing them up is a classic way to turn "
    "a bad deploy into an outage:")
d.table(
    ["Probe", "The question it asks", "When it fails"],
    [
        ["<b>livenessProbe</b>", "Is this container stuck (deadlocked, wedged)?",
         "Kubernetes <b>restarts</b> the container."],
        ["<b>readinessProbe</b>", "Can this pod take a request right now?",
         "The pod is <b>taken out of the Service</b>: it gets no traffic, but is not restarted."],
    ],
    [1.35 * inch, 2.55 * inch, 2.6 * inch],
)
d.callout("<b>The readinessProbe is what makes a rolling update safe.</b> Kubernetes starts new "
          "pods alongside the old ones and only sends them traffic once they pass readiness; the "
          "old pods keep serving until then. If the new version never becomes ready, the rollout "
          "stalls with the old version still serving, and <font face='Courier'>kubectl rollout "
          "undo</font> puts things back in one command. A liveness probe alone would not hold "
          "traffic back from a pod that has started but cannot yet serve.")
d.p("Keep liveness simple (is the process alive?) and let readiness check dependencies such as "
    "the database. A liveness probe that fails whenever the database is slow makes Kubernetes "
    "restart healthy pods and turns a database blip into an outage.")

d.h1("Namespaces and Isolation")
d.code(
    "kubectl create namespace staging\n"
    "kubectl apply -f deployment.yaml -n staging"
)
d.p("A namespace is a logical partition inside one cluster &mdash; a common way to run "
    "staging and production (or separate tenants) with the same manifests but isolated resources, "
    "similar in spirit to how SOJIP isolates tenants at the application layer rather than the "
    "infrastructure layer.")

d.h1("ConfigMaps and Secrets")
d.code(
    "kubectl create secret generic my-api-secrets \\\n"
    "  --from-literal=DATABASE_URL=postgresql://...\n\n"
    "# referenced in deployment.yaml:\n"
    "envFrom:\n"
    "  - secretRef: { name: my-api-secrets }"
)
d.callout("<b>A Secret is not encrypted by default</b> &mdash; it is only base64-encoded, so "
          "anyone who can read the Secret object can read the value. Restrict who has access "
          "(RBAC), and turn on encryption at rest in the cluster, before putting real credentials "
          "in one.")
d.exercise(
    "From compose to Kubernetes",
    "Translate your docker-compose API service into a Deployment + Service pair with a "
    "livenessProbe on <font face='Courier'>/health</font> and a readinessProbe on <font face='Courier'>/ready</font>, put its database URL into a Secret "
    "rather than a plain env var, and (if you have access to a cluster, or "
    "<font face='Courier'>minikube</font>/<font face='Courier'>kind</font> locally) apply it, "
    "then practice a rolling update by bumping the image tag.",
)

d.build(pdf_path("docker-and-orchestration"), "Docker & Orchestration")
print("Built PDF")

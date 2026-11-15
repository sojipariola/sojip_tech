# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sojip_pdf_kit import DocBuilder, pdf_path

d = DocBuilder()

d.cover(
    "APIs &amp; Databases",
    "FastAPI, Flask, SQL, SQLite, PostgreSQL, and Prisma &mdash; from one endpoint to a real, "
    "tenant-scoped backend",
    ["Teacher's Note &middot; Technical Curriculum", "Basics &middot; Intermediate &middot; Advanced"],
)

# ============================================================ BASICS
d.level_banner("Basics", "One endpoint, one table, one query.")
d.h1("SQL: Talking to a Table")
d.code(
    "CREATE TABLE tasks (\n"
    "    id INTEGER PRIMARY KEY,\n"
    "    title TEXT NOT NULL,\n"
    "    done BOOLEAN DEFAULT FALSE\n"
    ");\n\n"
    "INSERT INTO tasks (title) VALUES ('Write tests');\n\n"
    "SELECT * FROM tasks WHERE done = FALSE;\n\n"
    "UPDATE tasks SET done = TRUE WHERE id = 1;"
)
d.p("SQLite stores this in a single local file &mdash; zero setup, perfect for learning and small "
    "apps. PostgreSQL is the same language, running as a real server other apps connect to "
    "over the network.")

d.h1("Flask: The Smallest Real API")
d.code(
    "from flask import Flask, jsonify, request\n\n"
    "app = Flask(__name__)\n"
    "tasks = []\n\n"
    "@app.route(\"/tasks\", methods=[\"GET\"])\n"
    "def list_tasks():\n"
    "    return jsonify(tasks)\n\n"
    "@app.route(\"/tasks\", methods=[\"POST\"])\n"
    "def create_task():\n"
    "    task = request.get_json()\n"
    "    tasks.append(task)\n"
    "    return jsonify(task), 201\n\n"
    "if __name__ == \"__main__\":\n"
    "    app.run(debug=True)",
    "app.py",
)

d.h1("FastAPI: The Same Idea, With Validation Built In")
d.code(
    "from fastapi import FastAPI\n"
    "from pydantic import BaseModel\n\n"
    "app = FastAPI()\n"
    "tasks = []\n\n"
    "class Task(BaseModel):\n"
    "    title: str\n"
    "    done: bool = False\n\n"
    "@app.get(\"/tasks\")\n"
    "def list_tasks():\n"
    "    return tasks\n\n"
    "@app.post(\"/tasks\")\n"
    "def create_task(task: Task):\n"
    "    tasks.append(task)\n"
    "    return task",
    "main.py — run with: uvicorn main:app --reload",
)
d.callout("<b>The key difference:</b> in FastAPI, <font face='Courier'>task: Task</font> means a "
          "request missing <font face='Courier'>title</font>, or sending the wrong type, is "
          "rejected automatically with a clear 422 error &mdash; Flask's "
          "<font face='Courier'>request.get_json()</font> hands you a raw dict with no such check.")

d.exercise(
    "A tiny tasks API",
    "Build the FastAPI version above, then add a <font face='Courier'>DELETE /tasks/{index}</font> "
    "endpoint. Test it by running the server and using the interactive docs at "
    "<font face='Courier'>/docs</font> &mdash; FastAPI generates that page automatically from your "
    "Pydantic models.",
)

d.page_break()

# ============================================================ INTERMEDIATE
d.level_banner("Intermediate", "A real database, real joins, and a real schema tool.")
d.h1("SQL: Joins and Relationships")
d.code(
    "CREATE TABLE projects (\n"
    "    id SERIAL PRIMARY KEY,\n"
    "    name TEXT NOT NULL\n"
    ");\n\n"
    "CREATE TABLE tasks (\n"
    "    id SERIAL PRIMARY KEY,\n"
    "    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,\n"
    "    title TEXT NOT NULL\n"
    ");\n\n"
    "SELECT projects.name, tasks.title\n"
    "FROM projects\n"
    "JOIN tasks ON tasks.project_id = projects.id\n"
    "WHERE projects.name = 'Rover';"
)
d.p("<font face='Courier'>ON DELETE CASCADE</font> means deleting a project automatically deletes "
    "its tasks &mdash; the database enforces the relationship, so an orphaned task can never exist.")

d.h1("FastAPI + SQL: A Real Endpoint")
d.code(
    "from fastapi import FastAPI, Depends\n"
    "from sqlalchemy.orm import Session\n"
    "from sqlalchemy import select\n\n"
    "app = FastAPI()\n\n"
    "@app.get(\"/projects/{project_id}/tasks\")\n"
    "def get_tasks(project_id: int, db: Session = Depends(get_db)):\n"
    "    stmt = select(Task).where(Task.project_id == project_id)\n"
    "    return db.execute(stmt).scalars().all()",
)
d.p("<font face='Courier'>Depends(get_db)</font> is FastAPI's dependency injection: it hands the "
    "endpoint a fresh database session and guarantees it's closed afterward, whether the request "
    "succeeded or raised &mdash; the exact pattern SOJIP's own backend uses for every "
    "tenant-scoped endpoint.")

d.h1("PostgreSQL vs. SQLite: When Each Makes Sense")
d.table(
    ["", "SQLite", "PostgreSQL"],
    [
        ["Setup", "None &mdash; a file", "A running server process"],
        ["Concurrent writers", "One at a time", "Many, safely"],
        ["Good for", "Local dev, tests, small tools", "Anything with real traffic or multiple users"],
        ["Data types", "Loosely typed", "Strict, rich types (JSONB, arrays, UUID)"],
    ],
    [1.3 * 72, 2.4 * 72, 2.8 * 72],
)

d.h1("Prisma: Schema-First for Node.js")
d.code(
    "// schema.prisma\n"
    "model Project {\n"
    "  id    Int    @id @default(autoincrement())\n"
    "  name  String\n"
    "  tasks Task[]\n"
    "}\n\n"
    "model Task {\n"
    "  id        Int     @id @default(autoincrement())\n"
    "  title     String\n"
    "  done      Boolean @default(false)\n"
    "  project   Project @relation(fields: [projectId], references: [id])\n"
    "  projectId Int\n"
    "}"
)
d.code(
    "npx prisma migrate dev --name init   # creates the tables from the schema\n"
    "npx prisma studio                    # opens a GUI to browse your data"
)
d.code(
    "const tasks = await prisma.task.findMany({\n"
    "  where: { done: false },\n"
    "  include: { project: true },\n"
    "});",
    "querying from JavaScript/TypeScript — fully typed, no raw SQL string",
)
d.exercise(
    "Projects and tasks, for real",
    "Model the same Project/Task relationship in Prisma, run a migration, seed two projects with "
    "a few tasks each, and write one query that returns only undone tasks along with their "
    "project's name.",
)

d.page_break()

# ============================================================ ADVANCED
d.level_banner("Advanced", "Migrations, async, and multi-tenant isolation.")
d.h1("Migrations: Schema Changes as History")
d.p("Never hand-edit a production schema. A migration tool generates a versioned script for each "
    "change, so the schema's history is reproducible and reversible.")
d.code(
    "# Alembic (Python) — generates a migration by diffing models against the live schema\n"
    "alembic revision --autogenerate -m \"add gate_policy to tenants\"\n"
    "alembic upgrade head\n"
    "alembic downgrade -1   # roll back the most recent migration"
)
d.callout("<b>Real lesson from this project:</b> a hand-edited migration that runs the same "
          "<font face='Courier'>ADD COLUMN</font> twice succeeds on a clean database (autogenerate "
          "never made that mistake) but fails the moment it hits a database where the column "
          "already exists &mdash; and a failed migration inside one transaction can roll back "
          "every earlier migration in the same run, not just the broken one. Always test a new "
          "migration against a fresh database before merging it.")

d.h1("FastAPI: Async All the Way Down")
d.code(
    "from sqlalchemy.ext.asyncio import AsyncSession\n"
    "from fastapi import Depends\n\n"
    "@app.get(\"/projects/{project_id}/tasks\")\n"
    "async def get_tasks(project_id: int, db: AsyncSession = Depends(get_db)):\n"
    "    stmt = select(Task).where(Task.project_id == project_id)\n"
    "    result = await db.execute(stmt)\n"
    "    return result.scalars().all()"
)
d.p("Once one <font face='Courier'>await</font> is missing anywhere in the call chain, the whole "
    "point of async is lost &mdash; the request blocks the event loop exactly like sync code "
    "would, just with extra syntax.")

d.h1("Multi-Tenant Data Isolation")
d.p("The single most important rule in a multi-tenant system: every query touching tenant data "
    "filters by <font face='Courier'>tenant_id</font>, and that <font face='Courier'>tenant_id</font> "
    "comes from the authenticated request &mdash; never from a client-supplied parameter.")
d.code(
    "class TenantRepository:\n"
    "    def __init__(self, db, ctx):\n"
    "        self.db = db\n"
    "        self.ctx = ctx  # resolved from the JWT, not from the request body/query\n\n"
    "    def _base_query(self):\n"
    "        return select(self.model).where(self.model.tenant_id == self.ctx.tenant_id)",
    "the pattern SOJIP's own backend uses everywhere data is read",
)
d.callout("<b>Fail closed, not open:</b> if tenant context can't be resolved (bad or missing "
          "token), the request should be rejected outright &mdash; never silently fall back to "
          "&ldquo;no filter,&rdquo; which would leak every tenant's data to whoever asks.")

d.h1("Indexes: Why the Same Query Gets Slow")
d.code(
    "-- Without an index, this scans every row in a growing table\n"
    "SELECT * FROM tasks WHERE project_id = 42;\n\n"
    "CREATE INDEX ix_tasks_project_id ON tasks (project_id);\n"
    "-- Now it's a direct lookup instead of a full scan"
)
d.p("Index every foreign key you'll filter or join on, and every column you'll sort a "
    "leaderboard or list by. Don't index columns you'll never filter on &mdash; every index "
    "makes writes slightly slower to keep it updated.")

d.exercise(
    "Make it tenant-safe",
    "Add a <font face='Courier'>tenant_id</font> column to your Projects/Tasks tables, write a "
    "tiny repository class that only ever queries through <font face='Courier'>_base_query()</font> "
    "filtered by tenant, and prove isolation with a test: seed two tenants' data, query as tenant "
    "A, and assert tenant B's rows never appear.",
)

d.build(pdf_path("apis-and-databases"), "APIs & Databases")
print("Built PDF")

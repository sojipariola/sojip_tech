# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sojip_pdf_kit import DocBuilder, pdf_path

d = DocBuilder()

d.cover(
    "Python &amp; Packaging",
    "Python, Poetry, pyproject.toml, ruff, and pytest &mdash; from first script to production package",
    ["Teacher's Note &middot; Technical Curriculum", "Basics &middot; Intermediate &middot; Advanced"],
)

# ============================================================ BASICS
d.level_banner("Basics", "Get a script running, then get it tested and linted.")
d.h1("Python: The Core Language")
d.p("Python code runs top to bottom. Variables don't need a declared type &mdash; the type is "
    "attached to the value, not the name.")
d.code(
    "name = \"Ada\"\n"
    "age = 28\n"
    "is_student = True\n\n"
    "if age >= 18:\n"
    "    print(f\"{name} is an adult\")\n"
    "else:\n"
    "    print(f\"{name} is a minor\")",
    "hello.py",
)
d.h2("Functions")
d.code(
    "def greet(name: str, excited: bool = False) -> str:\n"
    "    ending = \"!\" if excited else \".\"\n"
    "    return f\"Hello, {name}{ending}\"\n\n"
    "print(greet(\"Ada\"))          # Hello, Ada.\n"
    "print(greet(\"Ada\", True))    # Hello, Ada!",
)
d.p("The <font face='Courier'>: str</font> and <font face='Courier'>-&gt; str</font> are type "
    "<b>hints</b>. Python doesn't enforce them at runtime, but tools like your editor and "
    "<font face='Courier'>ruff</font> use them to catch mistakes before you run anything.")
d.h2("Collections")
d.code(
    "students = [\"Ada\", \"Grace\", \"Alan\"]\n"
    "for s in students:\n"
    "    print(s)\n\n"
    "ages = {\"Ada\": 28, \"Grace\": 34}\n"
    "print(ages[\"Ada\"])           # 28\n"
    "print(ages.get(\"Bob\", 0))    # 0 — safe default if key is missing"
)

d.h1("pyproject.toml: One File Describes Your Project")
d.p("Modern Python projects declare everything &mdash; name, dependencies, and every tool's "
    "configuration &mdash; in a single <font face='Courier'>pyproject.toml</font> file, instead "
    "of scattering <font face='Courier'>setup.py</font>, <font face='Courier'>requirements.txt</font>, "
    "<font face='Courier'>pytest.ini</font>, and <font face='Courier'>.flake8</font> across the repo.")
d.code(
    "[project]\n"
    "name = \"my-first-package\"\n"
    "version = \"0.1.0\"\n"
    "requires-python = \">=3.11\"",
    "pyproject.toml (minimal)",
)
d.p("Poetry 2.x reads the standard <font face='Courier'>[project]</font> table shown here. Poetry 1.x "
    "kept the same information (name, version, dependencies) in its own "
    "<font face='Courier'>[tool.poetry]</font> table, and <font face='Courier'>poetry new</font> "
    "may generate that older layout depending on your version &mdash; it is equivalent. Everything "
    "else in this guide (groups, the lock file, build, publish) works the same either way.")

d.h1("Poetry: Installing and Running")
d.p("Poetry manages your virtual environment and dependencies for you.")
d.code(
    "poetry new my-first-package   # scaffold a new project\n"
    "cd my-first-package\n"
    "poetry add requests           # add a real dependency\n"
    "poetry run python main.py     # run inside the managed environment"
)

d.h1("pytest: Your First Test")
d.code(
    "# calculator.py\n"
    "def add(a, b):\n"
    "    return a + b",
)
d.code(
    "# test_calculator.py\n"
    "from calculator import add\n\n"
    "def test_add():\n"
    "    assert add(2, 3) == 5",
)
d.code("pytest -v", "run it")
d.p("pytest finds any file named <font face='Courier'>test_*.py</font> or "
    "<font face='Courier'>*_test.py</font> and runs every function starting with "
    "<font face='Courier'>test_</font> &mdash; no registration, no boilerplate.")

d.h1("ruff: Catching Mistakes Before You Run Them")
d.code("ruff check .        # find problems\nruff check --fix .  # fix the ones it safely can")
d.callout("<b>Practice:</b> Write a <font face='Courier'>temperature.py</font> with a function "
          "<font face='Courier'>celsius_to_fahrenheit(c)</font>, a test file that checks a couple "
          "of known conversions, and run both <font face='Courier'>pytest</font> and "
          "<font face='Courier'>ruff check .</font> against it.")

d.page_break()

# ============================================================ INTERMEDIATE
d.level_banner("Intermediate", "Structure a real project: classes, fixtures, and configuration.")
d.h1("Python: Classes and Dataclasses")
d.code(
    "from dataclasses import dataclass\n\n"
    "@dataclass\n"
    "class Task:\n"
    "    title: str\n"
    "    estimate_hours: float\n"
    "    done: bool = False\n\n"
    "t = Task(\"Write tests\", 2.5)\n"
    "print(t)  # Task(title='Write tests', estimate_hours=2.5, done=False)"
)
d.p("<font face='Courier'>@dataclass</font> writes <font face='Courier'>__init__</font>, "
    "<font face='Courier'>__repr__</font>, and <font face='Courier'>__eq__</font> for you from the "
    "field declarations &mdash; the same pattern SOJIP's own backend uses for its Pydantic schemas.")

d.h2("Comprehensions and Context Managers")
d.code(
    "# list comprehension\n"
    "squares = [n * n for n in range(10) if n % 2 == 0]\n\n"
    "# context manager — guarantees the file closes even if an error happens\n"
    "with open(\"notes.txt\") as f:\n"
    "    content = f.read()"
)

d.h2("Decorators")
d.code(
    "import time\n\n"
    "def timed(fn):\n"
    "    def wrapper(*args, **kwargs):\n"
    "        start = time.perf_counter()\n"
    "        result = fn(*args, **kwargs)\n"
    "        print(f\"{fn.__name__} took {time.perf_counter() - start:.4f}s\")\n"
    "        return result\n"
    "    return wrapper\n\n"
    "@timed\n"
    "def slow_add(a, b):\n"
    "    time.sleep(0.1)\n"
    "    return a + b"
)

d.h1("pyproject.toml: Tool Configuration Lives Here Too")
d.code(
    "[tool.poetry.group.dev.dependencies]\n"
    "pytest = \"^8.0\"\n"
    "ruff = \"^0.4\"\n\n"
    "[tool.ruff]\n"
    "line-length = 100\n"
    "target-version = \"py311\"\n\n"
    "[tool.pytest.ini_options]\n"
    "testpaths = [\"tests\"]\n"
    "markers = [\"unit: fast, no external services\"]",
)
d.p("A <b>dependency group</b> keeps test/lint tools out of your production dependency list "
    "&mdash; they're installed for development but never shipped.")

d.h1("Poetry: The Lock File")
d.p("<font face='Courier'>poetry.lock</font> pins the exact version of every dependency "
    "&mdash; direct and transitive &mdash; so &ldquo;works on my machine&rdquo; becomes &ldquo;works "
    "on every machine that runs <font face='Courier'>poetry install</font>.&rdquo; Commit it to git; "
    "never hand-edit it.")
d.code("poetry install          # installs exactly what's in poetry.lock\npoetry update requests  # bump one dependency and relock")

d.h1("pytest: Fixtures and Parametrize")
d.code(
    "import pytest\n\n"
    "@pytest.fixture\n"
    "def sample_task():\n"
    "    return Task(\"Write tests\", 2.5)\n\n"
    "def test_task_not_done_by_default(sample_task):\n"
    "    assert sample_task.done is False\n\n"
    "@pytest.mark.parametrize(\"c,f\", [(0, 32), (100, 212), (-40, -40)])\n"
    "def test_celsius_to_fahrenheit(c, f):\n"
    "    assert celsius_to_fahrenheit(c) == f"
)
d.p("A fixture builds a piece of test data once and hands it to every test that asks for it by "
    "parameter name. <font face='Courier'>parametrize</font> runs the same test body against many "
    "inputs without copy-pasting it.")

d.h1("ruff: Configuring Real Rules")
d.code(
    "[tool.ruff.lint]\n"
    "select = [\"E\", \"F\", \"I\", \"UP\"]  # errors, pyflakes, import sort, pyupgrade\n"
    "ignore = [\"E501\"]                # handled by formatter instead"
)
d.exercise(
    "Build a small task tracker",
    "Create a <font face='Courier'>Task</font> dataclass, a function that sorts a list of tasks "
    "by <font face='Courier'>estimate_hours</font>, a fixture providing 3 sample tasks, and a "
    "parametrized test proving the sort is correct for different orderings. Configure "
    "<font face='Courier'>[tool.ruff.lint]</font> to select at least E, F, and I.",
)

d.page_break()

# ============================================================ ADVANCED
d.level_banner("Advanced", "Async code, real fixture scoping, and a CI-ready package.")
d.h1("Python: async/await")
d.p("Async functions let one process handle many slow operations (network calls, database "
    "queries) concurrently without threads. This is exactly how SOJIP's own backend handles AI "
    "requests and database queries.")
d.code(
    "import asyncio\nimport httpx\n\n"
    "async def fetch_status(url: str) -> int:\n"
    "    async with httpx.AsyncClient() as client:\n"
    "        response = await client.get(url)\n"
    "        return response.status_code\n\n"
    "async def check_many(urls: list[str]) -> list[int]:\n"
    "    return await asyncio.gather(*(fetch_status(u) for u in urls))"
)
d.callout("<b>Gotcha:</b> calling an async function without <font face='Courier'>await</font> "
          "doesn't run it &mdash; it just creates a coroutine object that silently does nothing. "
          "This is the single most common async bug.")

d.h2("Generators")
d.code(
    "def batched(items, size):\n"
    "    batch = []\n"
    "    for item in items:\n"
    "        batch.append(item)\n"
    "        if len(batch) == size:\n"
    "            yield batch\n"
    "            batch = []\n"
    "    if batch:\n"
    "        yield batch"
)
d.p("A generator produces values lazily, one at a time, instead of building a full list in "
    "memory &mdash; essential once &ldquo;items&rdquo; means millions of database rows.")

d.h1("Poetry: Groups, Extras, and Publishing")
d.code(
    "[tool.poetry.group.docs.dependencies]\n"
    "mkdocs = \"^1.5\"\n\n"
    "poetry install --with docs      # opt into an extra group\n"
    "poetry install --only main      # production-only, no dev tools\n"
    "poetry build                    # produces dist/*.whl and *.tar.gz\n"
    "poetry publish                  # pushes to PyPI (or a private index)"
)

d.h1("What a Publishable Package Actually Needs")
d.code(
    "my-package/\n"
    "  pyproject.toml\n"
    "  README.md\n"
    "  src/\n"
    "    my_package/\n"
    "      __init__.py\n"
    "      cli.py\n"
    "  tests/\n"
    "    test_cli.py",
    "the src layout",
)
d.bullets([
    "<b>A name nobody else has.</b> Check it is free on pypi.org before you invest in it; names "
    "are first come, first served.",
    "<b>The <font face='Courier'>src/</font> layout.</b> It stops your tests from accidentally "
    "importing the folder you are standing in instead of the installed package, which is how "
    "&ldquo;it passes locally and breaks for everyone else&rdquo; happens.",
    "<b>Metadata that PyPI shows people:</b> <font face='Courier'>description</font>, "
    "<font face='Courier'>readme</font>, <font face='Courier'>license</font> and "
    "<font face='Courier'>requires-python</font> in <font face='Courier'>[project]</font>.",
    "<b>An entry point</b> if it is a tool: <font face='Courier'>[project.scripts]</font> with "
    "<font face='Courier'>mytool = \"my_package.cli:main\"</font> turns a function into a command "
    "that <font face='Courier'>pip install</font> puts on the user's path.",
    "<b>A new version every upload.</b> PyPI never lets you replace a released version, so bump it "
    "first: <font face='Courier'>poetry version patch</font>.",
])
d.code(
    "# authenticate with an API token, never your password\n"
    "poetry config pypi-token.pypi pypi-AgEI...\n\n"
    "# rehearse on TestPyPI first\n"
    "poetry config repositories.testpypi https://test.pypi.org/legacy/\n"
    "poetry publish --build -r testpypi\n\n"
    "# then prove it works from a clean environment\n"
    "python -m venv /tmp/check && /tmp/check/bin/pip install \\\n"
    "  --index-url https://test.pypi.org/simple/ my-package",
    "publishing, rehearsal first",
)

d.h1("pytest: Fixture Scope, Mocking, and conftest.py")
d.p("A fixture's <font face='Courier'>scope</font> controls how often it's rebuilt. This is "
    "exactly the pattern SOJIP's own backend tests use for a database connection that's expensive "
    "to set up once per test run, not once per test.")
d.code(
    "# conftest.py — fixtures here are available to every test in the folder\n"
    "import pytest\n\n"
    "@pytest.fixture(scope=\"session\")\n"
    "def db_engine():\n"
    "    engine = create_engine(TEST_DATABASE_URL)\n"
    "    yield engine          # tests run here\n"
    "    engine.dispose()      # cleanup, after every test in the session finishes\n\n"
    "@pytest.fixture\n"
    "def db_session(db_engine):\n"
    "    with Session(db_engine) as session:\n"
    "        yield session\n"
    "        session.rollback()   # undo anything the test wrote"
)
d.code(
    "from unittest.mock import AsyncMock, patch\n\n"
    "async def test_retries_on_timeout():\n"
    "    with patch(\"httpx.AsyncClient.post\", new=AsyncMock(side_effect=TimeoutError)):\n"
    "        with pytest.raises(AIServiceError):\n"
    "            await service.chat(\"system\", \"hello\")",
    "mocking an external call instead of hitting the real network",
)

d.h1("ruff + pytest in CI")
d.code(
    "# .github/workflows/ci.yml (excerpt)\n"
    "- run: pip install -r requirements.txt ruff\n"
    "- run: ruff check .\n"
    "- run: pytest -v --maxfail=1",
    "the exact shape SOJIP's own backend CI job uses",
)

d.h1("A Production pyproject.toml")
d.code(
    "[project]\n"
    "name = \"my-service\"\n"
    "version = \"1.0.0\"\n"
    "requires-python = \">=3.11\"\n"
    "dependencies = [\"fastapi\", \"sqlalchemy[asyncio]\", \"httpx\"]\n\n"
    "[tool.poetry.group.dev.dependencies]\n"
    "pytest = \"^8.0\"\n"
    "pytest-asyncio = \"^0.23\"\n"
    "ruff = \"^0.4\"\n\n"
    "[tool.ruff.lint]\n"
    "select = [\"E\", \"F\", \"I\", \"UP\", \"B\"]\n\n"
    "[tool.pytest.ini_options]\n"
    "asyncio_mode = \"auto\"\n"
    "markers = [\"unit: no external services\", \"integration: needs a live DB\"]",
)
d.exercise(
    "Ship it",
    "Take your Basics task tracker, convert one function to async (simulate an API call with "
    "<font face='Courier'>asyncio.sleep</font>), add a session-scoped fixture in "
    "<font face='Courier'>conftest.py</font>, mark your tests <font face='Courier'>unit</font> "
    "or <font face='Courier'>integration</font>, and wire a CI job that runs "
    "<font face='Courier'>ruff check .</font> then <font face='Courier'>pytest -m unit</font> on "
    "every push.",
)

d.build(pdf_path("python-and-packaging"), "Python & Packaging")
print("Built PDF")

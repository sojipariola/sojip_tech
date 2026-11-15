# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sojip_pdf_kit import DocBuilder, pdf_path

d = DocBuilder()

d.cover(
    "Node.js &amp; CLI Tooling",
    "Node.js, Commander, Click, and package manifests &mdash; from a script to a real command-line tool",
    ["Teacher's Note &middot; Technical Curriculum", "Basics &middot; Intermediate &middot; Advanced"],
)

# ============================================================ BASICS
d.level_banner("Basics", "Run JavaScript outside the browser, and read/write a manifest.")
d.h1("Node.js: JavaScript on the Server")
d.code(
    "// hello.js\n"
    "import { writeFileSync } from \"node:fs\";\n\n"
    "console.log(\"Hello from Node\");\n"
    "writeFileSync(\"out.txt\", \"saved!\");",
)
d.code("node hello.js")
d.p("Node runs the same JavaScript language as the browser, but with access to the filesystem, "
    "network sockets, and processes &mdash; things a browser deliberately doesn't allow web pages "
    "to touch.")

d.h1("The Manifest: package.json")
d.code(
    "{\n"
    "  \"name\": \"my-cli\",\n"
    "  \"version\": \"1.0.0\",\n"
    "  \"type\": \"module\",\n"
    "  \"bin\": { \"my-cli\": \"./index.js\" },\n"
    "  \"scripts\": {\n"
    "    \"start\": \"node index.js\",\n"
    "    \"test\": \"vitest\"\n"
    "  },\n"
    "  \"dependencies\": {\n"
    "    \"commander\": \"^12.0.0\"\n"
    "  }\n"
    "}",
    "package.json",
)
d.callout("<b>Why <font face='Courier'>\"type\": \"module\"</font>?</b> It tells Node to treat "
          "your <font face='Courier'>.js</font> files as modern ES modules, so "
          "<font face='Courier'>import</font>/<font face='Courier'>export</font> work &mdash; the "
          "format every example in this guide uses. Leave it out and Node assumes the older "
          "CommonJS format (<font face='Courier'>require()</font>), and the first "
          "<font face='Courier'>import</font> fails with &ldquo;Cannot use import statement "
          "outside a module.&rdquo;")
d.p("<font face='Courier'>package.json</font> is Node's equivalent of "
    "<font face='Courier'>pyproject.toml</font>: one file declaring your project's name, "
    "dependencies, and runnable scripts.")
d.code(
    "npm install           # installs everything in \"dependencies\"\n"
    "npm run start          # runs the \"start\" script\n"
    "npm install lodash     # adds a new dependency and updates package.json"
)

d.h1("Python CLI Basics: argparse")
d.code(
    "import argparse\n\n"
    "parser = argparse.ArgumentParser()\n"
    "parser.add_argument(\"name\")\n"
    "parser.add_argument(\"--shout\", action=\"store_true\")\n"
    "args = parser.parse_args()\n\n"
    "greeting = f\"Hello, {args.name}\"\n"
    "print(greeting.upper() if args.shout else greeting)",
    "greet.py",
)
d.code("python greet.py Ada --shout   # HELLO, ADA")

d.exercise(
    "Two tiny CLIs",
    "Write a Node script using <font face='Courier'>process.argv</font> that prints a greeting "
    "for a name passed on the command line, and a Python script using "
    "<font face='Courier'>argparse</font> that does the same with an optional "
    "<font face='Courier'>--shout</font> flag.",
)

d.page_break()

# ============================================================ INTERMEDIATE
d.level_banner("Intermediate", "Real CLI frameworks: subcommands, options, and help text for free.")
d.h1("Commander: Node.js CLIs")
d.code(
    "#!/usr/bin/env node\n"
    "import { Command } from \"commander\";\n\n"
    "const program = new Command();\n\n"
    "program\n"
    "  .name(\"tasks\")\n"
    "  .description(\"A tiny task manager\");\n\n"
    "program\n"
    "  .command(\"add <title>\")\n"
    "  .option(\"-p, --priority <level>\", \"priority\", \"normal\")\n"
    "  .action((title, options) => {\n"
    "    console.log(`Added \"${title}\" (priority: ${options.priority})`);\n"
    "  });\n\n"
    "program.parse();",
    "index.js",
)
d.code("tasks add \"Write tests\" --priority high")
d.p("Commander gives you subcommands, typed options, and a generated <font face='Courier'>"
    "--help</font> screen for free &mdash; the same shape as git's own "
    "<font face='Courier'>git commit -m \"...\"</font> interface.")

d.h1("Click: Python CLIs")
d.code(
    "import click\n\n"
    "@click.group()\n"
    "def cli():\n"
    "    \"\"\"A tiny task manager.\"\"\"\n\n"
    "@cli.command()\n"
    "@click.argument(\"title\")\n"
    "@click.option(\"--priority\", default=\"normal\", help=\"Task priority\")\n"
    "def add(title, priority):\n"
    "    click.echo(f'Added \"{title}\" (priority: {priority})')\n\n"
    "if __name__ == \"__main__\":\n"
    "    cli()",
    "tasks.py",
)
d.code("python tasks.py add \"Write tests\" --priority high\npython tasks.py --help")
d.p("Click's decorators build the same shape as Commander &mdash; a group of subcommands, each "
    "with typed arguments and options, help text generated automatically from your docstrings.")

d.h1("Making a Script Installable")
d.code(
    "[project.scripts]\n"
    "tasks = \"my_package.cli:cli\"",
    "pyproject.toml — after this, `pip install .` makes `tasks` a real shell command",
)
d.code(
    "\"bin\": { \"tasks\": \"./index.js\" }",
    "package.json — after `npm link`, `tasks` becomes a real shell command too",
)
d.exercise(
    "A real subcommand tool",
    "Build a task manager CLI (in either Commander or Click) with <font face='Courier'>add</font>, "
    "<font face='Courier'>list</font>, and <font face='Courier'>done &lt;id&gt;</font> "
    "subcommands, persisting tasks to a local JSON file between runs. Wire it up as an installable "
    "command via the manifest.",
)

d.page_break()

# ============================================================ ADVANCED
d.level_banner("Advanced", "Real-world CLI concerns: exit codes, piping, and packaging for distribution.")
d.h1("Exit Codes Are an API")
d.code(
    "import sys\n\n"
    "def main():\n"
    "    if not validate_input():\n"
    "        print(\"Error: invalid input\", file=sys.stderr)\n"
    "        sys.exit(1)\n"
    "    print(\"Success\")\n"
    "    sys.exit(0)"
)
d.code(
    "// Node: set the exit code and let the process finish on its own\n"
    "if (!validateInput()) {\n"
    "  console.error(\"Error: invalid input\");\n"
    "  process.exitCode = 1;\n"
    "}",
    "the same idea in Node",
)
d.p("In Node prefer <font face='Courier'>process.exitCode = 1</font> to "
    "<font face='Courier'>process.exit(1)</font>: <font face='Courier'>exit()</font> stops the "
    "process immediately and can cut off output that is still being written, which matters "
    "when your tool's output is piped into another program.")
d.callout("<b>A script that always exits 0</b> &mdash; even on failure &mdash; silently breaks "
          "every shell script or CI job that checks <font face='Courier'>$?</font> afterward. "
          "0 means success, anything else means failure; be deliberate about which one you return.")

d.h1("Respecting Pipes: stdin/stdout Discipline")
d.code(
    "import sys\n\n"
    "def main():\n"
    "    for line in sys.stdin:\n"
    "        print(line.strip().upper())\n\n"
    "if __name__ == \"__main__\":\n"
    "    main()",
    "upper.py — works standalone or piped",
)
d.code(
    "import { createInterface } from \"node:readline\";\n\n"
    "const lines = createInterface({ input: process.stdin });\n"
    "for await (const line of lines) {\n"
    "  console.log(line.trim().toUpperCase());\n"
    "}",
    "upper.js — the Node version, same behaviour when piped",
)
d.code("cat notes.txt | python upper.py | sort > sorted.txt")
d.p("A well-behaved CLI tool reads from stdin when no file argument is given, writes results to "
    "stdout, and sends errors/logs to stderr &mdash; that's what lets it compose with other tools "
    "in a pipeline instead of only working in isolation.")

d.h1("Configuration Precedence")
d.p("A CLI usually has several sources of the same setting. The conventional precedence, highest "
    "to lowest:")
d.bullets([
    "Explicit command-line flag (<font face='Courier'>--timeout 30</font>)",
    "Environment variable (<font face='Courier'>MYTOOL_TIMEOUT=30</font>)",
    "Project-local config file (<font face='Courier'>.mytoolrc</font>)",
    "User-global config file (<font face='Courier'>~/.config/mytool/config.toml</font>)",
    "Built-in default",
])
d.code(
    "import os\nimport click\n\n"
    "@click.command()\n"
    "@click.option(\"--timeout\",\n"
    "              default=lambda: int(os.environ.get(\"MYTOOL_TIMEOUT\", 10)))\n"
    "def run(timeout):\n"
    "    click.echo(f\"Using timeout={timeout}\")"
)

d.h1("Packaging for Distribution")
d.code(
    "# Python — build and publish a real installable package\n"
    "poetry build\n"
    "poetry publish\n\n"
    "# Node — publish to npm\n"
    "npm version patch\n"
    "npm publish"
)
d.p("A published CLI needs a stable <font face='Courier'>bin</font>/"
    "<font face='Courier'>[project.scripts]</font> entry, a version that follows semantic "
    "versioning, and a manifest that pins its own dependencies &mdash; so installing your tool "
    "doesn't silently break because a dependency shipped a breaking change last week.")

d.exercise(
    "A pipeline-friendly, distributable tool",
    "Extend your task manager CLI to read task titles from stdin when no arguments are given "
    "(so <font face='Courier'>echo \"New task\" | tasks add -</font> works), return a non-zero "
    "exit code when an operation fails (e.g. marking a nonexistent task done), and add config "
    "precedence for one setting (e.g. the storage file path) following the order above.",
)

d.build(pdf_path("nodejs-and-cli-tooling"), "Node.js & CLI Tooling")
print("Built PDF")

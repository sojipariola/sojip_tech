"""
Question bank for Phase Rush.

Each question tests something a student actually needs to know to pass
the real gate for that phase — these aren't trivia, they mirror the
checks in app.core.idea_gate, app.core.blueprint_lint, and
app.core.critical_path, and the checklists in the seeded teacher notes.

`correct_index` is never sent to the client. app.core.phase_rush looks
it up server-side from `id` when scoring a submission.
"""
from typing import TypedDict


class Question(TypedDict):
    id: str
    phase: str
    prompt: str
    choices: list[str]
    correct_index: int
    explanation: str


QUESTIONS: list[Question] = [
    # ---- idea -----------------------------------------------------
    {
        "id": "idea-01",
        "phase": "idea",
        "prompt": "Which Problem statement would pass a real gate check?",
        "choices": [
            "People waste time cooking.",
            "Graduate students cooking for the first time burn dinner "
            "twice a week because they only know two recipes.",
            "Cooking is hard.",
            "Our app helps people cook better.",
        ],
        "correct_index": 1,
        "explanation": "Specific, observable, and about the user's situation — "
        "not a restatement of your solution.",
    },
    {
        "id": "idea-02",
        "phase": "idea",
        "prompt": "How many peer validations does a Lean Canvas need before "
        "the Idea gate will pass?",
        "choices": ["1", "2", "3", "5"],
        "correct_index": 2,
        "explanation": "At least 3 — from classmates who haven't seen the idea yet.",
    },
    {
        "id": "idea-03",
        "phase": "idea",
        "prompt": "A canvas field contains only \"TBD\". What happens?",
        "choices": [
            "It passes — you can fill it in later.",
            "It's treated as empty and blocks the gate.",
            "It only warns, doesn't block.",
            "It's fine as long as 3 of 4 fields are complete.",
        ],
        "correct_index": 1,
        "explanation": "Under ~10 characters counts as empty — all four fields must "
        "have a real answer.",
    },
    # ---- plan -------------------------------------------------------
    {
        "id": "plan-01",
        "phase": "plan",
        "prompt": "Task B depends on Task A, and Task A depends on Task B "
        "(through a third task). What happens when you run the critical "
        "path calculation?",
        "choices": [
            "It picks whichever task was created first.",
            "It ignores the cycle and estimates anyway.",
            "It fails outright — cycles aren't a soft warning.",
            "It splits the tasks into two separate paths.",
        ],
        "correct_index": 2,
        "explanation": "A dependency cycle is a hard error. The calculator can't "
        "produce an honest ship date from a graph that contradicts itself.",
    },
    {
        "id": "plan-02",
        "phase": "plan",
        "prompt": "What does the critical path actually represent?",
        "choices": [
            "Every task in the project, in creation order.",
            "The shortest honest answer to 'when can we ship?'",
            "The tasks assigned to the most experienced teammate.",
            "The tasks with the lowest estimates.",
        ],
        "correct_index": 1,
        "explanation": "It's the longest chain of dependent tasks — the one thing "
        "that actually decides your ship date.",
    },
    # ---- blueprint ----------------------------------------------------
    {
        "id": "blueprint-01",
        "phase": "blueprint",
        "prompt": "Which node will the Blueprint linter warn about?",
        "choices": [
            "A 'Database' node with PostgreSQL as its tech stack.",
            "A 'Worker' node with an empty tech stack.",
            "A note node with no tech stack.",
            "A 'Web' node with Next.js as its tech stack.",
        ],
        "correct_index": 1,
        "explanation": "Every node except notes needs a concrete technology, and the "
        "Blueprint gate won't pass until each one has a tech stack.",
    },
    {
        "id": "blueprint-02",
        "phase": "blueprint",
        "prompt": "You have a public, unauthenticated POST edge with no rate "
        "limit marked. What does the linter do?",
        "choices": [
            "Nothing — public endpoints are exempt.",
            "Flags it — an unauthenticated, unlimited mutation is a real "
            "abuse vector.",
            "Auto-adds authentication for you.",
            "Only flags it if it's a DELETE.",
        ],
        "correct_index": 1,
        "explanation": "An unauthenticated POST, PUT, PATCH or DELETE is an error that "
        "blocks the gate, and a public one with no rate limit also gets a warning.",
    },
    {
        "id": "blueprint-03",
        "phase": "blueprint",
        "prompt": "When does the Blueprint linter fail a diagram outright, before "
        "checking anything else?",
        "choices": [
            "When it has no nodes at all.",
            "When it has fewer than 5 nodes.",
            "When there's no database node.",
            "When no deployment target is named.",
        ],
        "correct_index": 0,
        "explanation": "An empty diagram fails straight away. A backend with no database "
        "is only a note, and a frontend with no backend is a warning.",
    },
    # ---- scaffold -----------------------------------------------------
    {
        "id": "scaffold-01",
        "phase": "scaffold",
        "prompt": "Your Blueprint says FastAPI, but you scaffold a Node "
        "template. What should you do?",
        "choices": [
            "Keep going — you can swap frameworks later.",
            "Update the Blueprint to match after the fact.",
            "Stop and re-scaffold with the template that matches your "
            "actual Blueprint.",
            "It doesn't matter, the gate doesn't check this.",
        ],
        "correct_index": 2,
        "explanation": "The scaffold should match the plan you already committed "
        "to at the Blueprint gate, not the other way around.",
    },
    {
        "id": "scaffold-02",
        "phase": "scaffold",
        "prompt": "You just generated your repo. What's the very next thing "
        "to verify?",
        "choices": [
            "That it has a license file.",
            "That local dev actually boots from the generated scaffold.",
            "That the README mentions SOJIP.",
            "That it has more than 50 files.",
        ],
        "correct_index": 1,
        "explanation": "A scaffold that doesn't boot is a debugging session, not "
        "a starting point — verify this before writing feature code.",
    },
    # ---- development ----------------------------------------------------
    {
        "id": "development-01",
        "phase": "development",
        "prompt": "Which commit message would the AI Mentor find more useful?",
        "choices": [
            "fix bug",
            "update code",
            "Fix race condition in scaffold job polling by locking on job_id",
            "changes",
        ],
        "correct_index": 2,
        "explanation": "It says *why*, not just *what* — a diff already shows what "
        "changed.",
    },
    {
        "id": "development-02",
        "phase": "development",
        "prompt": "A student squashes three weeks of commits into one giant "
        "commit right before a gate check. What should a teacher ask?",
        "choices": [
            "Nothing — squashing is always good hygiene.",
            "Why none of that history was worth keeping.",
            "Whether they used git rebase or git merge.",
            "How many lines changed in total.",
        ],
        "correct_index": 1,
        "explanation": "Squashing away the history right before review hides the "
        "actual working process from the reviewer.",
    },
    # ---- deployment ----------------------------------------------------
    {
        "id": "deployment-01",
        "phase": "deployment",
        "prompt": "The frontend loads fine in production. Is the deployment "
        "gate satisfied?",
        "choices": [
            "Yes, that's the whole check.",
            "No — you still need to verify the backend health endpoint "
            "directly.",
            "Yes, as long as it also loads on mobile.",
            "No — you need 100 concurrent users to test with.",
        ],
        "correct_index": 1,
        "explanation": "A loading frontend proves static assets are served — "
        "nothing about the backend, database, or auth.",
    },
    {
        "id": "deployment-02",
        "phase": "deployment",
        "prompt": "Where should production secrets live?",
        "choices": [
            "In a committed .env file so the team can see them.",
            "In the platform's secret manager, never committed.",
            "Hardcoded in the deployment script.",
            "In a shared spreadsheet.",
        ],
        "correct_index": 1,
        "explanation": "Never in a committed file — the platform's own secret "
        "manager is what the deployment gate expects.",
    },
    # ---- maintenance ----------------------------------------------------
    {
        "id": "maintenance-01",
        "phase": "maintenance",
        "prompt": "A retrospective describes every decision as having worked "
        "out perfectly. What's missing?",
        "choices": [
            "Nothing — that's a strong retrospective.",
            "An honest answer to 'what would you do differently?'",
            "More screenshots.",
            "A longer changelog.",
        ],
        "correct_index": 1,
        "explanation": "A retrospective with no missteps hasn't actually reflected "
        "yet — the gate expects a real, transferable lesson.",
    },
    {
        "id": "maintenance-02",
        "phase": "maintenance",
        "prompt": "What does every changelog entry need, beyond a description?",
        "choices": [
            "A screenshot",
            "A severity that matches what actually happened",
            "A customer quote",
            "A cost estimate",
        ],
        "correct_index": 1,
        "explanation": "Severity should reflect what actually broke or shipped — "
        "not what feels more impressive to report.",
    },
    # ---- more questions, so every phase has a full round of 5 -----------
    # Each is grounded in a real rule: app.core.idea_gate, app.core.critical_path,
    # app.core.blueprint_lint, the gates in api/v1/endpoints/phase_advance.py,
    # the health check in deployments.py and the retrospective/release schemas.
    {
        "id": "idea-04",
        "phase": "idea",
        "prompt": "The same classmate validates your canvas three times. How many "
        "validations does the Idea gate count?",
        "choices": ["3", "1", "0", "2"],
        "correct_index": 1,
        "explanation": "Each classmate counts once per phase, so you need three "
        "different people.",
    },
    {
        "id": "idea-05",
        "phase": "idea",
        "prompt": "Your project's gate policy is \"strict\". What does the Idea gate "
        "need on top of the usual checks?",
        "choices": [
            "A fifth canvas field.",
            "A teacher's written approval.",
            "The canvas locked for review.",
            "Five peer validations instead of three.",
        ],
        "correct_index": 2,
        "explanation": "Strict mode adds one requirement: lock the canvas so it can't "
        "change while it's being reviewed.",
    },
    {
        "id": "plan-03",
        "phase": "plan",
        "prompt": "Which of these blocks the Plan gate?",
        "choices": [
            "A task with an estimate of one day.",
            "Two tasks that can run at the same time.",
            "A task marked \"nice to have\".",
            "A task with no owner.",
        ],
        "correct_index": 3,
        "explanation": "Every task needs an owner. A task nobody owns is a task "
        "nobody is going to do.",
    },
    {
        "id": "plan-04",
        "phase": "plan",
        "prompt": "Your critical path is 24 days and your budget is 20 days. What "
        "does the Plan gate say?",
        "choices": [
            "It passes, because budgets are only a guide.",
            "It fails: trim the path or extend the budget.",
            "It passes once you add more people.",
            "It moves the deadline for you.",
        ],
        "correct_index": 1,
        "explanation": "When a budget is set, the critical path has to fit inside "
        "it. Otherwise the plan is promising a date it can't hit.",
    },
    {
        "id": "plan-05",
        "phase": "plan",
        "prompt": "Task C depends on Task A (3 days) and Task B (5 days). A and B "
        "both start on day 0. When is the earliest C can start?",
        "choices": ["Day 3", "Day 8", "Day 5", "Day 0"],
        "correct_index": 2,
        "explanation": "A task can start only when its slowest dependency is done: "
        "the later of day 3 and day 5.",
    },
    {
        "id": "blueprint-04",
        "phase": "blueprint",
        "prompt": "Your Next.js frontend node has an arrow straight to the PostgreSQL "
        "node. What does the linter do?",
        "choices": [
            "Nothing, because it's a read-only connection.",
            "Reports an error: the frontend should talk to a backend.",
            "Shows a warning you can ignore.",
            "Adds a backend node for you.",
        ],
        "correct_index": 1,
        "explanation": "Reaching the database from the browser exposes its credentials "
        "and skips your business logic, so it blocks the gate.",
    },
    {
        "id": "blueprint-05",
        "phase": "blueprint",
        "prompt": "An API call arrow in your diagram has no method or path. What "
        "happens at the Blueprint gate?",
        "choices": [
            "It passes, because the arrow already shows the connection.",
            "The method is assumed to be GET and it passes.",
            "It's blocked until you set both the method and the path.",
            "Only the path is required.",
        ],
        "correct_index": 2,
        "explanation": "An API arrow has to say what it calls, such as GET "
        "/api/climate, so reviewers and the security checks know what it does.",
    },
    {
        "id": "scaffold-03",
        "phase": "scaffold",
        "prompt": "What does the gate from Scaffold to Development actually check?",
        "choices": [
            "That a repository has been generated and linked to the project.",
            "That the README is at least 500 words.",
            "That every test already passes.",
            "That the project has a logo.",
        ],
        "correct_index": 0,
        "explanation": "Development works inside the repository that Scaffold creates, "
        "so you can't move on without one.",
    },
    {
        "id": "scaffold-04",
        "phase": "scaffold",
        "prompt": "Your Blueprint is a command-line tool written in Python, with no "
        "user interface. Which starter template fits?",
        "choices": [
            "Next.js + FastAPI",
            "Chrome extension",
            "Electron desktop app",
            "Python command-line tool",
        ],
        "correct_index": 3,
        "explanation": "Pick the template that matches the design you committed to: a "
        "web stack would give you a UI you'd have to delete.",
    },
    {
        "id": "scaffold-05",
        "phase": "scaffold",
        "prompt": "Why does the Development phase need the repository Scaffold links "
        "to your project?",
        "choices": [
            "To count your lines of code.",
            "Commit reviews read your commits from that repository.",
            "So teachers can download a zip file.",
            "It doesn't; any folder on your laptop works.",
        ],
        "correct_index": 1,
        "explanation": "The AI review fetches each commit's changes from the linked "
        "GitHub repository, so it can't review code that isn't there.",
    },
    {
        "id": "development-03",
        "phase": "development",
        "prompt": "What does the AI commit review check your code against?",
        "choices": [
            "Your project's Blueprint.",
            "The most popular repository on GitHub.",
            "A generic style guide only.",
            "Your classmates' code.",
        ],
        "correct_index": 0,
        "explanation": "The review is given your system design, so it can tell you when "
        "the code drifts from the plan you already had approved.",
    },
    {
        "id": "development-04",
        "phase": "development",
        "prompt": "Your Blueprint marks POST /orders as authenticated, but your commit "
        "adds that route with no login check. What should the review flag?",
        "choices": [
            "Nothing, because the Blueprint was only a draft.",
            "The commit message is too short.",
            "The code breaks a security decision in your Blueprint.",
            "The route should be renamed.",
        ],
        "correct_index": 2,
        "explanation": "Security decisions in the Blueprint are promises. Code that "
        "quietly drops them is exactly what a review exists to catch.",
    },
    {
        "id": "development-05",
        "phase": "development",
        "prompt": "Which commit is easiest to review well?",
        "choices": [
            "A week of unrelated changes in one commit.",
            "Only formatting changes mixed with a new feature.",
            "Every file in the repository touched at once.",
            "One focused change you can describe in a sentence.",
        ],
        "correct_index": 3,
        "explanation": "A small, single-purpose commit lets the reviewer check that it "
        "does what it says, and nothing else.",
    },
    {
        "id": "deployment-03",
        "phase": "deployment",
        "prompt": "The health check on your deployment gets HTTP 500. Does it count "
        "as healthy?",
        "choices": [
            "Yes, because the server answered.",
            "No: only 2xx and 3xx responses count as healthy.",
            "Yes, if the frontend still loads.",
            "Only on weekends.",
        ],
        "correct_index": 1,
        "explanation": "A 500 means the server crashed while handling the request. The "
        "gate needs at least one deployment that's actually working.",
    },
    {
        "id": "deployment-04",
        "phase": "deployment",
        "prompt": "You enter http://localhost:3000 as your deployment URL. What "
        "happens when you run the health check?",
        "choices": [
            "It's refused: only public http(s) addresses can be checked.",
            "It checks your own laptop.",
            "It passes automatically.",
            "It switches to port 80.",
        ],
        "correct_index": 0,
        "explanation": "A deployment has to be reachable on the public internet. "
        "Localhost and private network addresses are refused.",
    },
    {
        "id": "deployment-05",
        "phase": "deployment",
        "prompt": "Besides one healthy deployment, what else must you have before "
        "moving on to Maintenance?",
        "choices": [
            "A custom domain name.",
            "A thousand visitors.",
            "At least one documented environment variable.",
            "A mobile app.",
        ],
        "correct_index": 2,
        "explanation": "Documenting your settings is part of shipping. Even "
        "NODE_ENV=production counts.",
    },
    {
        "id": "maintenance-03",
        "phase": "maintenance",
        "prompt": "How long must your retrospective be before the AI will critique it?",
        "choices": [
            "At least 10 words.",
            "At least 1,000 words.",
            "Any length at all.",
            "At least 100 words.",
        ],
        "correct_index": 3,
        "explanation": "Under 100 words there isn't enough reflection to give useful "
        "feedback on.",
    },
    {
        "id": "maintenance-04",
        "phase": "maintenance",
        "prompt": "You fixed a small bug and added nothing new. Which release "
        "severity fits?",
        "choices": [
            "Major",
            "Patch",
            "Minor",
            "None, because fixes don't need a changelog.",
        ],
        "correct_index": 1,
        "explanation": "Patch is for fixes, minor for new features and major for "
        "changes that break how people already use it.",
    },
    {
        "id": "maintenance-05",
        "phase": "maintenance",
        "prompt": "What are the three prompts of a SOJIP retrospective?",
        "choices": [
            "What surprised you, what you'd do differently, and the lesson you'll "
            "carry forward.",
            "Your best feature, your worst bug, and your final grade.",
            "Lines of code, hours spent, and commits made.",
            "Who helped, who didn't, and who should be thanked.",
        ],
        "correct_index": 0,
        "explanation": "They move you from what happened to what you'll do next time.",
    },
]


def questions_for_phase(phase: str) -> list[Question]:
    return [q for q in QUESTIONS if q["phase"] == phase]


def question_by_id(question_id: str) -> Question | None:
    for q in QUESTIONS:
        if q["id"] == question_id:
            return q
    return None

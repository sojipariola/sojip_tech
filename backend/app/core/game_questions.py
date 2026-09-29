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
        "prompt": "Which node description would the security linter flag?",
        "choices": [
            "PostgreSQL",
            "a database",
            "Next.js frontend",
            "FastAPI backend",
        ],
        "correct_index": 1,
        "explanation": "\"a database\" isn't a concrete tech stack — the linter wants "
        "a real, named technology.",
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
        "explanation": "Any mutating edge that's genuinely public must be "
        "rate-limited, since it isn't gated by auth.",
    },
    {
        "id": "blueprint-03",
        "phase": "blueprint",
        "prompt": "What's the minimum a Blueprint needs to avoid failing outright?",
        "choices": [
            "At least a frontend and a backend node.",
            "At least 5 nodes total.",
            "A database node specifically.",
            "A deployment target named.",
        ],
        "correct_index": 0,
        "explanation": "An empty or single-node diagram fails before the linter "
        "even checks individual rules.",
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
]


def questions_for_phase(phase: str) -> list[Question]:
    return [q for q in QUESTIONS if q["phase"] == phase]


def question_by_id(question_id: str) -> Question | None:
    for q in QUESTIONS:
        if q["id"] == question_id:
            return q
    return None

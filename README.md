# Homeschool Agent Starter

A clean, blank starter template for building a family school-management assistant and Socratic study coach. Zero student data or credentials included.

## Folder Structure

```text
homeschool-agent-starter/
├── README.md
├── ARCHITECTURE.md               # Why deterministic classification comes before the LLM
├── .env.example                  # Local environment template
├── config/
│   ├── courses.example.json      # Courses, teachers, live class links, external tool hints
│   ├── breaks.example.json       # Official school break dates (auto-skips scheduled texts)
│   └── family_roles.example.json # Parent vs Student access allowlist
├── prompts/
│   ├── parent_system_prompt.md   # Ground-truth Parent Assistant rules + teacher email cards
│   ├── student_system_prompt.md  # Warm, Socratic Study Coach (hints, never direct answers)
│   └── tool_runtime_rules.md     # Parent vs Student tool and context separation
├── app/
│   ├── config.py                 # Loads config JSON + prompt templates
│   ├── classifier.py             # Deterministic 7-state LMS classifier + wins + retake ranker
│   ├── db.py                     # SQLite snapshots, paper overrides, threads
│   ├── context.py                # Role-scoped context builders (Parent vs Student)
│   └── server.py                 # Lightweight HTTP API scaffold
├── bin/
│   ├── sync_lms.py               # Canvas REST sync + demo mode
│   └── schedule_sms.py           # Break-aware morning / midday / EOD parent check-ins
├── launchd/
│   ├── com.family.homeschool-morning.plist.example
│   └── com.family.homeschool-midday.plist.example
├── web/
│   └── README.md                 # Parent dashboard vs Student coach UI layout
├── tests/
│   └── test_classifier.py        # Unit tests for all safety rules
├── data/                         # Local runtime state (gitignored)
└── secrets/                      # Local tokens/keys (gitignored)
```

## 2-Minute Demo (No Credentials Needed)

```bash
# 1. Run unit tests for the 7-state classifier
python3 -m unittest discover -s tests -v

# 2. Run a demo LMS sync (populates data/school_agent.db with sample assignments)
python3 bin/sync_lms.py --demo

# 3. Preview a morning parent check-in message
python3 bin/schedule_sms.py morning --dry-run --ignore-break

# 4. Start the local API scaffold
python3 -m app.server
```

## Adapting It for Your Kids

1. Copy the three `config/*.example.json` files to `courses.json`, `breaks.json`, and `family_roles.json` and edit for your family.
2. Copy `.env.example` to `.env` and plug in your LMS token (or swap `bin/sync_lms.py` for a persistent browser session if your school restricts Canvas API tokens).
3. Wire your preferred LLM SDK inside `app/server.py` (`generate_reply()`) using `prompts/parent_system_prompt.md` and `prompts/student_system_prompt.md`.
4. Wire your preferred SMS/notification transport inside `bin/schedule_sms.py` (`send_notification()`) and load the `launchd/*.plist.example` schedules if running on a Mac.

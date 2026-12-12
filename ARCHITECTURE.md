# Architecture Overview

Most DIY homeschool bots fail for one simple reason: they dump raw LMS JSON into an LLM and ask "what is missing?"

LMS platforms like Canvas are notoriously noisy:
- In-class bellringers and paper worksheets show up as `unsubmitted` or `missing` until graded days later.
- External tools (`NoRedInk`, `STEMscopes`, `Tuva`, `PhET`) often lag syncing scores back to Canvas.
- Locked future modules show up with no submission.
- Passing raw data straight to an LLM causes false accusations that erode trust with your kid.

## The 5-Part Pattern

```text
  LMS (Canvas API / Persistent Browser Session)
                      |
                      v
        bin/sync_lms.py (Python Sync)
                      |
                      v
   app/classifier.py (Deterministic 7-State Engine)
     1. online_open              (verified actionable)
     2. submitted                (graded / turned in / excused)
     3. in_class_inconclusive    (NEVER marked undone)
     4. paper_not_visible        (cannot prove undone in LMS)
     5. external_tool_unverified (check external tool first)
     6. locked_upcoming          (future unlock date)
     7. parent_confirmed_done    (parent paper override)
                      |
                      v
         SQLite Snapshot (app/db.py)
            /                    \
           v                      v
  Parent View                  Student View
  - Wins first                 - ONLY student_safe_actionable items
  - Grades w/ denominators     - Socratic hints, never direct answers
  - Retakes ranked by ROI      - Zero grades / missing flags / parent notes
  - Teacher email draft cards  - Polite teacher email draft cards
  - Break-aware SMS schedule
```

## Key Lessons Built Into This Starter

1. **Classify deterministically before the LLM runs.** Keep hard rules in `app/classifier.py`, not just in prompts.
2. **Separate Parent and Student context at the code layer.** `app/context.py` builds two completely different views so parent audit commentary never leaks into the student's study coach.
3. **Lead with wins.** `extract_wins()` pulls early submissions, strong scores (>= 85%), and retake effort to the top of every parent digest.
4. **Make schedules break-aware and pausable.** `bin/schedule_sms.py` checks `config/breaks.json` automatically and supports an instant 1-file pause (`touch data/SCHED_OFF`).
5. **Keep outbound messages human-confirmed.** Teacher emails are rendered as editable `email-draft` cards rather than auto-sent.

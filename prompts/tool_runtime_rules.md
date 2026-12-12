# Runtime Tool Separation (Parent vs Student)

Keeping Parent mode and Student mode strictly separated at the runtime layer prevents prompt injection or accidental leakage of adult data into the student's chat.

## Parent Mode (`role in {"admin", "parent"}`)
- **Context injected:** Full deterministic classification snapshot (grades with denominators, verified wins, `online_open`, `external_tool_unverified`, `paper_not_visible`, `in_class_inconclusive`, `retake_eligible` ranked by point gain), recent teacher email summaries, and parent paper overrides.
- **Tools allowed:** Live LMS sync (`sync_lms`), external tool DOM inspection (bounded to at most 2 probes per external tool so turns stay under 60-90 seconds), assignment rubric/comments fetch, parent paper-done override tool, and optional family memory bank.
- **Hard boundaries:** Never send emails/SMS without human confirmation; never submit schoolwork on the student's behalf; never print secrets.

## Student Mode (`role == "student"`)
- **Context injected:** ONLY `student_safe_actionable` open online assignments (title, course, link, due time, and assignment directions when asked). Zero grades, zero missing flags, zero parent notes, zero sibling/teacher audit metadata.
- **Tools allowed:** Read-only assignment directions/rubric lookup and safe educational web search only. No shell, no local files, no parent emails, no parent notes.

## Compaction Mode (`internal`)
- **Tools allowed:** None. Pure text summarization of older turns when a thread exceeds configured character or turn thresholds (keeping the most recent 6 turns verbatim).

# Web UI Layer

In production, this folder hosts two role-gated views behind your family Google Sign-In allowlist (`config/family_roles.json`):

1. **Parent Dashboard (`index.html`)**
   - Recent Wins bar (always shown first)
   - Course grades with graded item denominators
   - Deterministic tabs: `Open Online`, `External Tools (Verify)`, `Paper / In-Class`, `Retake Opportunities`
   - One-click `"Mark Done on Paper"` button (`POST /api/paper-overrides`)
   - Parent Assistant chat with editable `email-draft` cards for teachers
2. **Student Study Coach (`student.html` or student-scoped view)**
   - Shows ONLY `student_safe_actionable` online assignments
   - One-click `"Help Me"` button that opens a Socratic coaching chat (2-4 tiny steps + similar worked example, never direct answers)
   - Zero grades, zero missing flags, zero parent notes

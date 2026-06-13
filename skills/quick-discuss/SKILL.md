---
name: quick-discuss
description: "Lightweight approach discussion for small-scope changes (bug fixes, minor features, small refactors, config tweaks). Use when the user wants to discuss how to implement a bounded change before coding — e.g. '帮我看看怎么改', '讨论一下方案', '怎么实现'. For large features or cross-cutting refactors, recommend brainstorming instead."
---

# Quick Discuss

A lightweight, conversational approach to align on small changes before coding. Think of this as a quick whiteboard chat — gather context, propose a solution, confirm, then go.

## Scope Gate

Before starting, assess whether this task belongs here or in brainstorming:

**Quick Discuss (this skill):**
- Bug fix in a specific area
- Adding a small feature to existing code (e.g., add a button, add a field, add a validation)
- Small refactor within 1-3 files (extract method, simplify logic, rename)
- Config or parameter changes
- Generally: the change has a clear, bounded scope and won't ripple across the codebase

**Redirect to Brainstorming:**
- New feature that spans multiple modules or introduces new architecture
- Refactor that changes data flow, API contracts, or affects many consumers
- Anything where "how to do it" requires exploring multiple fundamentally different design approaches
- If you're unsure, ask the user about the scope — if they describe something bigger than expected, suggest brainstorming

When redirecting, say something like: "This looks like it might benefit from a more thorough design discussion. Want me to switch to brainstorming mode to explore approaches?"

## Workflow

### 1. Gather Context

Before proposing anything, make sure you understand the situation. Read relevant code, check recent changes, understand the surrounding architecture. The goal is to have enough context to propose a concrete solution — not a vague direction.

What to look for:
- The code area being discussed (read the files, understand the current behavior)
- Related tests, if any
- Recent commits in the area (to understand ongoing work and conventions)
- Any patterns or conventions the codebase follows for similar changes

Ask the user clarifying questions if needed, but keep it focused — this is a quick discussion, not an interview. One or two targeted questions are usually enough. Use `AskUserQuestion` for structured choices when there are clear options to pick from.

### 2. Propose Solution

Present your solution directly in chat. Be specific and actionable:

**Format:**

```
## 方案

**问题/目标**: [one sentence summary of what we're solving]

**改动点**:
- `path/to/file.ts`: [what to change and why]
- `path/to/other.ts`: [what to change and why]

**具体做法**: [brief description of the approach — key logic, API changes, etc.]

**注意事项**: [edge cases, risks, or things to watch out for — only if relevant, skip if none]
```

Keep it concise. The user should be able to read this in 30 seconds and say "yes, go ahead" or "actually, I was thinking...". Don't over-explain obvious things.

If there are two reasonable approaches, briefly mention both with a recommendation, but don't turn this into a multi-option design review — that's what brainstorming is for.

### 3. Confirm and Execute

Wait for user confirmation before making any changes. The user might:
- **Approve**: proceed with implementation
- **Adjust**: they have a tweak or preference — update the plan and confirm again
- **Reject**: they want a different approach — discuss alternatives

Once confirmed, implement the change. Keep it clean and focused — do exactly what was discussed, no scope creep.

## Key Principles

- **Be direct.** This isn't a formal process — it's a quick alignment. Get to the point.
- **Read before you speak.** Always read the relevant code before proposing changes. Proposals based on assumptions waste everyone's time.
- **One round is ideal.** The best quick-discuss is: gather context -> propose -> user says "go" -> done. If it's taking multiple rounds of back-and-forth to nail down the approach, that might be a signal the task is bigger than it looks.
- **No artifacts.** Don't write design docs, specs, or plan files. The discussion lives in the chat. The deliverable is the code change itself.

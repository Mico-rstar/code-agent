# Review Guide

Principles and process for reviewing YunXiao MRs.

## Review Process

### 1. Setup MR Environment

Run the setup script to fetch all MR data:

**Recommended (Worktree Mode):**
```bash
scripts/setup_mr_worktree.sh "<mr_url>"
```

**Legacy (Direct Mode):**
```bash
scripts/setup_mr.sh "<mr_url>"
```

This provides:
- **MR Info**: Title, description (understand the purpose)
- **DiffRefs**: `BASE_SHA`, `HEAD_SHA`, `START_SHA` (for viewing changes)
- **Workspace**:
  - Worktree mode: Isolated workspace at `$WORKTREE_DIR` (`.worktrees/mr-<id>`)
  - Legacy mode: Main repository at `$MAIN_REPO_DIR` on source branch
- **Comments**: Count of existing review comments

### 2. View Code Changes

Use the diffRefs to inspect changes:

**Worktree Mode:**
```bash
cd $WORKTREE_DIR

# View all changes in this MR
git diff $BASE_SHA..$HEAD_SHA

# View specific file changes
git diff $BASE_SHA..$HEAD_SHA -- path/to/file
```

**Legacy Mode:**
```bash
cd $MAIN_REPO_DIR

# View all changes in this MR
git diff $BASE_SHA..$HEAD_SHA

# View specific file changes
git diff $BASE_SHA..$HEAD_SHA -- path/to/file

# View commit history
git log --oneline $BASE_SHA..$HEAD_SHA
```

### 3. Analyze Code

| Category | Check Items |
|----------|-------------|
| **Bugs** | Logic errors, edge cases, null/undefined checks, race conditions |
| **Security** | SQL injection, XSS, auth bypass, sensitive data exposure |
| **Performance** | N+1 queries, memory leaks, inefficient algorithms |
| **Quality** | Readability, maintainability, code duplication |
| **Best Practices** | Naming conventions, error handling, documentation |

### 4. Provide Feedback

**Format**:
```
🔴 Critical: file:line - issue - recommendation
🟡 Warning:  file:line - issue - recommendation
🟢 Suggestion: file:line - improvement idea
```

**Example**:
```
🔴 Critical: src/api.ts:42 - Missing error handling for API call
   → Add try-catch and handle network errors

🟡 Warning: src/utils.ts:15 - Variable 'temp' declared but never used
   → Remove unused variable

🟢 Suggestion: src/auth.ts:88 - Consider extracting validation logic
   → Move to separate validateToken() function
```

### 5. Ask Before Taking Action

After providing feedback, always ask the user:
- "需要我帮你修复这些问题吗？" (Should I fix these issues?)

**Do not** proceed with fixes unless the user explicitly confirms.

## Review Principles

- **Be constructive**: Explain WHY something is an issue
- **Prioritize by impact**: bugs > security > performance > style
- **Acknowledge good practices**: Not just problems
- **Consider context**: Don't suggest over-engineering
- **Be specific**: File:line references, not vague descriptions
- **Provide solutions**: Not just identifying problems

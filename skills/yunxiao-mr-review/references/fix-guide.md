# Fix Guide

Principles and process for fixing MR review comments.

## Fix Modes

### Mode A: Auto-Fix (Default)
Agent automatically fixes all comments and commits. Requires confirmation only before push.

### Mode B: Interactive Fix (Step-by-Step)
Agent presents each comment and asks for confirmation before fixing. See [Interactive Workflow](#interactive-workflow) below.

## Fix Process

### 1. Setup MR Environment

Run the setup script:

**Recommended (Worktree Mode):**
```bash
scripts/setup_mr_worktree.sh "<mr_url>"
```

**Legacy (Direct Mode):**
```bash
scripts/setup_mr.sh "<mr_url>"
```

The script provides:
- MR metadata (title, description)
- DiffRefs for viewing changes
- Workspace:
  - Worktree mode: Isolated workspace at `$WORKTREE_DIR` (`.worktrees/mr-<id>`)
  - Legacy mode: Main repository at `$MAIN_REPO_DIR` on source branch
- Comments count (you need to fetch detailed comments via API)

### 2. Fetch Detailed Comments

The setup script only returns the comment count. Fetch full comment details via API:
```bash
curl -X POST "https://yunxiao.devops.xiaohongshu.com/v2/cr/api/note/list" \
  -H "Content-Type: application/json" \
  -H "Cookie: $AUTH_COOKIES" \
  -H "useremail: $YUNXIAO_USER_EMAIL" \
  -d "{\"project_id\":\"$PROJECT_ID\",\"mr_iid\":\"$MR_ID\",\"diff_version_id\":\"null\",\"from_commit_id\":\"\",\"to_commit_id\":\"\",\"note_type\":\"line\"}"
```

### 3. Categorize Comments

| Category | Description | Priority |
|----------|-------------|----------|
| **Bug Fix** | Logic errors, crashes, incorrect behavior | High |
| **Security** | Vulnerabilities, auth issues | High |
| **Code Style** | Naming, formatting | Low |
| **Optimization** | Performance improvements | Medium |
| **Suggestion** | Nice-to-have improvements | Low |

### 4. Apply Fixes Directly on Source Branch

**Important**: Fix directly on the source branch (already checked out by setup script).

**Worktree Mode:**
```bash
cd $WORKTREE_DIR
# Already on source branch in isolated workspace, start fixing
```

**Legacy Mode:**
```bash
cd $MAIN_REPO_DIR
# Already on source branch, start fixing
```

### 5. Fix Each Comment

For each comment:

1. **Understand context** - Read surrounding code, understand the issue
2. **Plan the fix** - Minimal change to address the comment
3. **Apply fix** - Make the change
4. **Verify** - Ensure fix addresses the comment completely

### 6. Verify All Fixes

Before committing, verify:
- Run tests: `npm test` / `pytest` / `gradle test`
- No new issues introduced
- Functionality preserved
- All review comments addressed

### 7. Commit and Push Changes

```bash
# Stage changes
git add .

# Commit with descriptive message
git commit -m "fix: resolve review comments from MR #${MR_ID}

- Fix issue 1: description
- Fix issue 2: description
"

# Push to source branch
git push origin $SOURCE_BRANCH
```

Changes will be automatically added to the existing MR.

### 8. Cleanup Worktree (Worktree Mode Only)

After successfully pushing fixes, cleanup the worktree:

```bash
# Return to main directory
cd $MAIN_REPO_DIR/..

# Remove worktree for this MR
./scripts/cleanup_worktrees.sh --mr $MR_ID
```

**Benefits of cleanup:**
- Frees disk space
- Prevents workspace clutter
- Removes temporary review environment
- Main workspace remains untouched throughout

**Note:** In legacy mode, the script auto-restores your original branch, so no cleanup needed.

---

## Interactive Workflow

Use this when user explicitly requests step-by-step confirmation.

### Phase 1: Discovery (MUST wait for user input)

Fetch and present all comments:

```bash
# Get detailed comments
curl -X POST "https://yunxiao.devops.xiaohongshu.com/v2/cr/api/note/list" \
  -H "Content-Type: application/json" \
  -H "Cookie: $AUTH_COOKIES" \
  -H "useremail: $YUNXIAO_USER_EMAIL" \
  -d "{\"project_id\":\"$PROJECT_ID\",\"mr_iid\":\"$MR_ID\",\"diff_version_id\":\"null\",\"from_commit_id\":\"\",\"to_commit_id\":\"\",\"note_type\":\"line\"}"
```

Present to user:
```
🔍 发现 4 条待处理评论：

┌─ [1] src/utils/helper.ts:42 ──────────────────────────────┐
│ 评论者: reviewer@company.com                              │
│ 内容: "这里应该添加 null 检查"                             │
│ 代码行: return data.name.toUpperCase();                   │
└───────────────────────────────────────────────────────────┘

┌─ [2] src/api/client.ts:88 ────────────────────────────────┐
│ 评论者: lead@company.com                                  │
│ 内容: "建议提取为常量"                                    │
│ 代码行: const TIMEOUT = 30000;                            │
└───────────────────────────────────────────────────────────┘

💡 请选择：
• 输入 "all" - 修复所有评论（仍会逐个确认）
• 输入 "1,2,4" - 只修复选中的编号
• 输入 "skip" - 暂时跳过，不执行任何操作
```

**⛔ STOP: Wait for user response. Do not proceed until user replies.**

### Phase 2: Fix One-by-One

For each selected comment:

1. **Show current code**
2. **Explain planned fix**
3. **ASK for confirmation**:
   ```
   即将修复 [1] src/utils/helper.ts:42

   计划修改:
   - 添加可选链操作符 ?.
   - 添加默认值防止 undefined

   修改后代码:
   return data?.name?.toUpperCase() ?? 'UNKNOWN';

   确认执行？ (是/y/yes / 否/n/no / 查看上下文/v/view)
   ```

4. **Apply fix ONLY after confirmation**
5. **Show diff immediately**:
   ```bash
   git diff src/utils/helper.ts
   ```
6. **Ask next action**:
   ```
   ✅ 修复完成

   接下来：
   • "继续" / "c" - 修复下一个
   • "撤销" / "u" - 撤销此修改
   • "完成" / "d" - 结束，准备提交
   ```

**⛔ STOP: Wait for user response after each fix.**

### Phase 3: Pre-Commit Review

After all fixes are done:

```bash
# Show summary
echo "=== 修改摘要 ==="
git diff --stat

echo "=== 完整 Diff ==="
git diff
```

Ask for commit confirmation:
```
📦 准备提交

修改文件: 3 个
插入: +45 行
删除: -12 行

提交信息建议:
fix: resolve review comments from MR #123

- Add null checks in utils (评论 #1)
- Extract constants in api client (评论 #2)
- Fix error handling (评论 #4)

确认提交？ (是/否)
```

**⛔ STOP: Wait for explicit confirmation before `git commit`.**

### Phase 4: Pre-Push Confirmation

```
🚀 准备推送

目标分支: $SOURCE_BRANCH
当前状态: $COMMIT_HASH

⚠️ 推送后将更新 MR，此操作不可撤销

确认推送到远程？ (是/否)
```

**⛔ STOP: Wait for explicit confirmation before `git push`.**

### Interactive Mode Safety Checklist

- [ ] Presented all comments before fixing
- [ ] Got user selection (which to fix)
- [ ] Asked confirmation for EACH individual fix
- [ ] Showed diff after EACH fix
- [ ] Asked before `git commit`
- [ ] Asked before `git push`
- [ ] Respected "stop/skip/undo" commands immediately

### Emergency Commands (User can say anytime)

| User says | Agent action |
|-----------|-------------|
| "stop" / "停止" / "算了" | Stop immediately, show current state |
| "undo" / "撤销" | Revert last change with `git checkout -- <file>` |
| "skip this" / "跳过" | Skip current comment, move to next |
| "status" / "状态" | Show git status and what's been done |
| "diff" / "查看修改" | Show current uncommitted changes |

## Fix Principles

- **One issue per change** - Don't bundle unrelated fixes
- **Minimal changes** - Fix only what's needed, nothing more
- **Preserve style** - Match existing code conventions
- **Add tests** - If fix is complex or covers edge case
- **Document complex fixes** - Add comments explaining WHY
- **Don't over-fix** - Address the comment, don't refactor unrelated code

## Agent Safety Checks

**Agent responsibilities before taking action:**

| When | Check | Action |
|------|-------|--------|
| Before setup script | Workspace clean? | Warn about uncommitted changes |
| Before fixing | Comments fetched? | Ensure API call succeeded |
| Before commit | Changes staged? | Verify with `git status` |
| Before push | Commits exist? | Verify with `git log` |

## Common Fix Patterns

### Missing Error Handling
```typescript
// Before
const data = fetchData();

// After
try {
  const data = fetchData();
} catch (error) {
  logger.error('Failed to fetch data', error);
  throw new AppError('Data fetch failed');
}
```

### Null Check
```typescript
// Before
return user.name.toUpperCase();

// After
return user?.name?.toUpperCase() ?? 'UNKNOWN';
```

### Code Duplication
```typescript
// Before: duplicated validation
if (email && email.includes('@')) { ... }
if (email && email.includes('@')) { ... }

// After: extract to function
function isValidEmail(email: string): boolean {
  return email?.includes('@') ?? false;
}
```

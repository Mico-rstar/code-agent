---
name: yunxiao-mr-review
description: >
  Manages XHS YunXiao merge requests and PingCode bugs. Handles MR review, creation, approval,
  and updates. Creates PingCode bugs with auto field-mapping. Supports MR-bug binding.
  Use when user provides YunXiao MR URL, or mentions: 云效/yunxiao, review/创建/approve MR,
  LGTM, 创建pingcode/提bug.
---

# YunXiao MR Review & PingCode Bug Creation

**What this skill does**:
- Review, fix, create, approve, and update YunXiao MRs
- Create PingCode bug work items with intelligent field inference
- Automated git workspace management for safe code changes

**When to use**:
- User provides YunXiao MR URL (strongest trigger)
- User mentions: 云效, yunxiao, review MR, 修复MR, 创建MR, 通过MR
- User asks to create PingCode bug: 创建pingcode, 提bug

---

## Table of Contents

### YunXiao MR Operations
1. [Review Mode](#review-mode) - Analyze code and provide feedback
2. [Fix Mode](#fix-mode) - Auto-fix review comments
3. [Create Mode](#create-mode) - Create new MRs (supports work item binding)
4. [Approve Mode](#approve-mode) - One-click MR approval
5. [Update Mode](#update-mode) - Modify MR title/description and bind work items

### PingCode Operations
6. [PingCode Bug Creation](#pingcode-bug-creation) - Create bugs with smart inference

### Integration Workflows
7. [PingCode ↔ MR Integration](#pingcode--mr-integration) - Bidirectional workflow integration

### Technical Details
8. [Prerequisites](#prerequisites) - Required tools and auth
9. [References](#references) - Detailed guides

---

## Review Mode

**Trigger**: "帮我 review 这个 MR", "看看这个 MR"

**Quick Workflow**:
```bash
# 1. Setup environment
python scripts/yunxiao.py setup "<mr_url>"

# 2. View changes
git diff $BASE_SHA..$HEAD_SHA

# 3. Analyze and provide structured feedback
```

**What Agent should do**:
1. Run `python scripts/yunxiao.py setup` to fetch MR data
2. Use `git diff` to view code changes
3. Analyze: code quality, bugs, security, performance
4. Provide structured feedback

→ **See [Review Guide](references/review-guide.md)** for detailed principles and examples

---

## Fix Mode

**Trigger**: "帮我修复这个 MR 的评论/问题"

⚠️ **CRITICAL**: Agent MUST ask for user confirmation before committing/pushing

**Quick Workflow**:
```bash
# 1. Setup environment
python scripts/yunxiao.py setup "<mr_url>"

# 2. Fetch and fix comments (requires confirmation)
# 3. Commit and push changes
# 4. Provide feedback
```

**Two Sub-Modes**:

### Auto-Fix Mode
- Agent presents all comments
- User confirms once
- Agent fixes all issues in one batch

### Interactive Fix Mode
**Trigger**: "交互式修复", "先让我确认"

- Agent presents comments one by one
- User confirms each fix separately
- More control, step-by-step verification

→ **See [Fix Guide](references/fix-guide.md)** for detailed workflow and safety rules

---

## Create Mode

**Trigger**: "帮我创建MR", "提MR", "发起MR", "创建合并请求", "创建MR并关联bug"

⚠️ **CRITICAL**: Agent MUST preview and ask for confirmation before creating MR

**Quick Workflow**:
```bash
# 1. Ensure code is pushed
git push origin $(git rev-parse --abbrev-ref HEAD)

# 2. Preview first (recommended)
python scripts/yunxiao.py create --target main --title "feat: xxx" --dry-run

# 3. Create basic MR
python scripts/yunxiao.py create --target main --title "feat: xxx"

# 4. Create MR with PingCode work items (recommended for bug fixes)
python scripts/yunxiao.py create --target main --title "fix: xxx" --work-items 805642,805643
```

**Common Options**:
- `--target <branch>` - Target branch (REQUIRED)
- `--source <branch>` - Source branch (default: current branch)
- `--title <title>` - Custom MR title (default: auto-generate from commits)
- `--description <desc>` - Custom description (default: auto-generate)
- `--work-items <ids>` - PingCode work item IDs, comma-separated (e.g., "805642,805643")
- `--dry-run` - Preview only, don't create
- `--json` - Output JSON format for programmatic usage

**Important Notes**:

⚠️ **API Limitations**: Uses simplified `/v2/cr/api/mr/create_cr` API with basic MR creation (no reviewer assignment, squash options, etc.).

→ **See [Create Guide](references/create-guide.md)** for full options and examples

---

## Approve Mode

**Trigger**: "通过这个MR", "approve这个MR", "LGTM"

⚠️ **CRITICAL**: Agent MUST confirm with user before calling approve API

**Quick Workflow**:
```bash
python scripts/yunxiao.py approve "<mr_url>" --score 5 --comment "通过"
```

**What it does**:
- Calls YunXiao approve API
- Marks MR as "通过"
- Shows result to user

---

## Update Mode

**Trigger**: "修改MR标题", "更新MR描述", "关联工作项到MR", "bind work item to MR"

⚠️ **CRITICAL**: Agent MUST preview changes and confirm before updating

**Quick Workflow**:
```bash
# Update title only
python scripts/yunxiao.py update "<mr_url>" --title "New title"

# Update description only
python scripts/yunxiao.py update "<mr_url>" --description "New description"

# Bind PingCode work items
python scripts/yunxiao.py update "<mr_url>" --work-items "805642,805643"

# Update title and bind work items together
python scripts/yunxiao.py update "<mr_url>" --title "fix: login crash" --work-items "805642"
```

**Update Options**:
- `--title <title>` - Update MR title
- `--description <desc>` - Update MR description
- `--work-items <ids>` - Bind work items (comma-separated, e.g., "805642,805643")

---

## PingCode Bug Creation

**Trigger**: "创建pingcode", "提pingcode bug", "创建bug"

### Quick Start

```bash
# First time: Initialize workspace (EASIEST - just paste PingCode URL)
python scripts/pingcode/pingcode.py --init --url "https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3"
# Automatically extracts workspace_id=60 from URL

# Alternative: Initialize with workspace ID
python scripts/pingcode/pingcode.py --init --workspace-id 60

# Preview before creating (REQUIRED)
python scripts/pingcode/pingcode.py --workspace-id 60 --data '{
  "name": "Bug标题",
  "owner": "user@xiaohongshu.com",
  "priority": "000003",
  "businessLine": "0000005320",
  "technicalComplexity": "000003",
  "bugType": ["0000010000"],
  "isNewFeatureBug": "000001"
}' --dry-run

# Create bug after confirmation
python scripts/pingcode/pingcode.py --workspace-id 60 --data '{...}'
```

### Agent Workflow

⚠️ **CRITICAL**: MUST preview and confirm before creating

1. **Check config**: `~/.pingcode-config.json` (init with `--url` if missing)

   If missing, ask user:
   ```
   我来帮你创建 PingCode bug。首先需要初始化配置。

   请提供 PingCode URL（推荐）或工作区 ID：

   示例 URL：https://pingcode2.devops.xiaohongshu.com/my-space/60/0000000795/tasks?viewId=3
   工作区 ID：60（质效研发）、25（研效稳定性治理）
   ```

2. **Infer fields**: user input → git context → XHS_USER_EMAIL → lastCreated

3. **Preview**: `--dry-run` (REQUIRED)

4. **Confirm with user** (unless explicitly said "不需要确认")
   ```
   即将创建 PingCode Bug：
     标题: xxx
     负责人: xxx
     优先级: xxx
     ...
   确认创建吗？
   ```

5. **Create**: Run without `--dry-run` after user confirms

→ **See [PingCode API Reference](references/pingcode/api-reference.md#complete-workflows)** for complete workflow details

### Configuration Structure

**File**: `~/.pingcode-config.json` - Stores `formMeta` (workspace fields) and `lastCreated` (template learning).

→ **See [PingCode Field Reference](references/pingcode/field-reference.md#configuration-system)** for JSON structure and examples

### Workspace-Specific Fields

- **Workspace 60** (质效研发): 9 required fields
- **Workspace 25** (研效稳定性治理): 11 required fields

**Inference Priority**: User input → Git context → XHS_USER_EMAIL → lastCreated → defaults

→ **See [PingCode Field Reference](references/pingcode/field-reference.md)** for field reference, inference strategies, and examples

---

## PingCode ↔ MR Integration

Full bidirectional integration between PingCode bug tracking and YunXiao MR workflow.

### Workflow 1: PingCode First (Recommended)

**Use when**: Starting from a bug report

```bash
# Step 1: Create PingCode bug
python scripts/pingcode/pingcode.py --workspace-id 60 --data '{
  "name": "修复登录崩溃",
  "owner": "user@xiaohongshu.com",
  ...
}' --dry-run  # Preview first

python scripts/pingcode/pingcode.py --workspace-id 60 --data '{...}'
# Returns: workItemId=805642

# Step 2: Fix the bug and commit
git checkout -b fix/login-crash
# ... make fixes ...
git commit -m "fix: resolve login crash issue"
git push origin fix/login-crash

# Step 3: Create MR with work item attached
python scripts/yunxiao.py create \
  --target main \
  --title "fix: resolve login crash issue" \
  --work-items 805642 \
  --dry-run  # Preview first

python scripts/yunxiao.py create --target main --title "..." --work-items 805642
# MR is created with PingCode bug already linked
```

**Benefits**:
- ✅ One-step creation with full traceability
- ✅ Work item visible in MR from the start
- ✅ Cleaner workflow (no post-creation binding needed)

### Workflow 2: MR First (Alternative)

**Use when**: MR exists, need to link bugs later

```bash
# Step 1: Create MR (already exists)
python scripts/yunxiao.py create --target main --title "fix: some bug"
# Returns: MR URL

# Step 2: Create PingCode bug
python scripts/pingcode/pingcode.py --workspace-id 60 --data '{...}'
# Returns: workItemId=805643

# Step 3: Bind work item to existing MR
python scripts/yunxiao.py update \
  "https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=12345&mrId=678" \
  --work-items "805643"
```

**Use cases**:
- Forgot to link work item during MR creation
- Bug report created after MR submission
- Need to add additional related bugs to existing MR

### Workflow 3: Batch Binding

**Use when**: One MR fixes multiple bugs

```bash
# Create multiple bugs
python scripts/pingcode/pingcode.py --workspace-id 60 --data '{...}'  # Returns 805644
python scripts/pingcode/pingcode.py --workspace-id 60 --data '{...}'  # Returns 805645

# Option A: Bind all during MR creation
python scripts/yunxiao.py create \
  --target main \
  --title "fix: multiple login issues" \
  --work-items 805644,805645

# Option B: Bind to existing MR
python scripts/yunxiao.py update "<mr_url>" --work-items "805644,805645"
```

### Verification

After binding, verify in YunXiao MR page:
1. Visit the MR URL
2. Check "关联工作项" section
3. Click work item link to jump to PingCode

**Full traceability loop**:
```
PingCode Bug ←→ YunXiao MR ←→ Git Commits
```

---

## Prerequisites

### Required Tools
- `git` with SSH configured
- `python3` for all scripts (yunxiao.py, worktree.py, pingcode.py)

### Authentication

**Environment Variables**:
- `XHS_USER_EMAIL` - Pre-set in environment (do NOT manually export)

⚠️ **IMPORTANT**: Agent MUST NOT manually `export` or override `XHS_USER_EMAIL`. SSO handles authentication on remote machines.

---

## References

**YunXiao MR Operations**:
- [Review Guide](references/review-guide.md) - Review principles and process
- [Fix Guide](references/fix-guide.md) - Fix principles and safety rules
- [Create Guide](references/create-guide.md) - Create MR API and options
- [Troubleshooting](references/troubleshooting.md) - Common issues
- [Worktree Usage](references/worktree-usage.md) - Git worktree isolation

**PingCode Operations**:
- [PingCode Overview](references/pingcode/overview.md) - Quick start and URL parsing
- [PingCode Field Reference](references/pingcode/field-reference.md) - Configuration, field types, inference
- [PingCode API Reference](references/pingcode/api-reference.md) - Workflows, APIs, troubleshooting

**Key Scripts**:
- `scripts/yunxiao.py` - Unified YunXiao CLI (create, approve, update, setup)
- `scripts/yunxiao_client.py` - YunXiao API client library
- `scripts/worktree.py` - Git worktree management (create, list, cleanup)
- `scripts/pingcode/pingcode.py` - PingCode bug creation
- `scripts/pingcode/pingcode_client.py` - PingCode API client library

---

## Progressive Disclosure Principle

This skill follows progressive disclosure:

1. **SKILL.md** (this file): High-level overview, quick start, triggers
2. **References/** (detailed guides): Deep dive into each mode
3. **Scripts**: Implementation details (read only when needed)

**Agent should**:
- Start with SKILL.md for overview and quick reference
- Read specific reference guides when user requests that mode
- Trust the guides - they contain complete workflows and examples
- Don't read all references upfront - load on demand

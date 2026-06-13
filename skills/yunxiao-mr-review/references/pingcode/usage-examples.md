# PingCode Bug Creation - Usage Examples

This document demonstrates the URL auto-parsing feature for PingCode bug creation.

## Table of Contents

1. [Initialization](#initialization)
2. [Creating Bugs](#creating-bugs)
3. [Error Handling](#error-handling)
4. [Multi-Workspace Setup](#multi-workspace-setup)

---

## Initialization

### Method 1: URL Auto-Parsing (RECOMMENDED)

**Scenario**: New user wants to start using PingCode bug creation.

```bash
# User simply pastes their current PingCode page URL
export XHS_USER_EMAIL=user@xiaohongshu.com

python create_bug.py --init --url "https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3"
```

**Output**:
```
ℹ Extracted workspace_id from URL: 60
Initializing PingCode configuration...
  Workspace ID: 60
  User Email: user@xiaohongshu.com
  Fetching form metadata...
  ✓ Found 9 required fields
✓ Configuration initialized for workspace 60
✓ Config saved to /Users/username/.pingcode-config.json
```

**What happens**:
1. Script parses URL and extracts `workspace_id=60`
2. Fetches form metadata from PingCode API
3. Saves required fields to `~/.pingcode-config.json`
4. Ready to create bugs!

### Method 2: Manual Workspace ID (Alternative)

**Scenario**: User already knows their workspace ID.

```bash
python create_bug.py --init --workspace-id 60
```

**Output**:
```
Initializing PingCode configuration...
  Workspace ID: 60
  User Email: user@xiaohongshu.com
  Fetching form metadata...
  ✓ Found 9 required fields
✓ Configuration initialized for workspace 60
✓ Config saved to /Users/username/.pingcode-config.json
```

---

## Creating Bugs

### Basic Bug Creation

**Scenario**: User wants to create a simple bug.

```bash
# Preview first (ALWAYS recommended)
python create_bug.py --workspace-id 60 --data '{
  "name": "修复登录页面崩溃",
  "owner": "user@xiaohongshu.com",
  "priority": "000003",
  "businessLine": "0000005320",
  "technicalComplexity": "000003",
  "bugType": ["0000010000"],
  "isNewFeatureBug": "000001"
}' --dry-run
```

**Output**:
```
============================================================
PingCode Bug 工作项 - 待提交数据
============================================================

所属空间: 质效研发

提交数据:
{
  "workSpaceId": "60",
  "subTypeId": "1234567890",
  "name": "修复登录页面崩溃",
  "owner": "user@xiaohongshu.com",
  "priority": "000003",
  "businessLine": "0000005320",
  "technicalComplexity": "000003",
  "bugType": ["0000010000"],
  "isNewFeatureBug": "000001"
}
============================================================

[Dry run mode] 不会实际创建
```

**After Confirmation**:
```bash
# Remove --dry-run to actually create
python create_bug.py --workspace-id 60 --data '{
  "name": "修复登录页面崩溃",
  "owner": "user@xiaohongshu.com",
  "priority": "000003",
  "businessLine": "0000005320",
  "technicalComplexity": "000003",
  "bugType": ["0000010000"],
  "isNewFeatureBug": "000001"
}'
```

**Output**:
```
============================================================
PingCode Bug 工作项 - 待提交数据
============================================================

所属空间: 质效研发

提交数据:
{...}
============================================================

创建 PingCode Bug 中...

✅ PingCode Bug 创建成功
ID: 804900
URL: https://pingcode2.devops.xiaohongshu.com/work-item-detail/804900
✓ 所属空间: 质效研发
✓ Configuration saved to /Users/username/.pingcode-config.json
```

### Using Template Learning

**Scenario**: User creates multiple similar bugs.

```bash
# First bug (manual values)
python create_bug.py --workspace-id 60 --data '{
  "name": "Bug 1",
  "owner": "user@xiaohongshu.com",
  "priority": "000002",
  "businessLine": "0000005320",
  "technicalComplexity": "000003",
  "bugType": ["0000010000"],
  "isNewFeatureBug": "000001"
}'

# After creation, lastCreated is saved to config
# Claude can now read these values and suggest them for the next bug

# Second bug (Claude infers from lastCreated)
# Claude sees:
# - priority: {"id": "000002", "label": "P1"}
# - businessLine: {"id": "0000005320", "label": "质效研发"}
# And suggests the same values
```

---

## Error Handling

### Invalid URL Domain

```bash
python create_bug.py --init --url "https://invalid.com/my-space/60/tasks"
```

**Output**:
```
ERROR: Invalid PingCode URL: https://invalid.com/my-space/60/tasks
Expected format: https://pingcode2.devops.xiaohongshu.com/my-space/{workspace_id}/...
```

### Missing Both URL and Workspace ID

```bash
python create_bug.py --init
```

**Output**:
```
ERROR: Please provide --workspace-id or --url for initialization
Example with URL: python create_bug.py --init --url 'https://pingcode2.devops.xiaohongshu.com/my-space/60/...'
Example with ID:  python create_bug.py --init --workspace-id 60
```

### Configuration Not Found

```bash
python create_bug.py --workspace-id 60 --data '{...}'
# (when ~/.pingcode-config.json doesn't exist)
```

**Output**:
```
ERROR: Configuration not found. Initialization required.
Please run: python create_bug.py --init --workspace-id <workspace_id>
Example: python create_bug.py --init --workspace-id 60
```

---

## Multi-Workspace Setup

### Initialize Multiple Workspaces

**Scenario**: User works with multiple PingCode workspaces.

```bash
# Initialize workspace 60 (质效研发)
python create_bug.py --init --url "https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3"

# Initialize workspace 25 (研效稳定性治理)
python create_bug.py --init --url "https://pingcode2.devops.xiaohongshu.com/my-space/25/0000002468/tasks?viewId=5"
```

**Configuration** (`~/.pingcode-config.json`):
```json
{
  "version": "2.0",
  "workspaces": {
    "60": {
      "name": "质效研发",
      "formMeta": {...},
      "lastCreated": {...}
    },
    "25": {
      "name": "研效稳定性治理",
      "formMeta": {...},
      "lastCreated": {...}
    }
  },
  "userEmail": "user@xiaohongshu.com"
}
```

### Switch Between Workspaces

```bash
# Create bug in workspace 60
python create_bug.py --workspace-id 60 --data '{...}'

# Create bug in workspace 25
python create_bug.py --workspace-id 25 --data '{...}'

# Use default workspace (first one)
python create_bug.py --data '{...}'
```

---

## Tips for Claude AI Integration

### Recommended Workflow

1. **Check configuration**:
   ```bash
   cat ~/.pingcode-config.json
   ```

2. **If config missing, initialize with URL**:
   - Ask user: "Please paste your PingCode page URL"
   - Run: `python create_bug.py --init --url "<user_url>"`

3. **Read configuration to understand fields**:
   - `formMeta.fields`: Required fields for this workspace
   - `lastCreated`: Last-used values (template learning)

4. **Infer field values**:
   - From user input
   - From git context (commit message → name, author → owner)
   - From environment (XHS_USER_EMAIL → owner)
   - From lastCreated (priority, businessLine, etc.)

5. **Preview with --dry-run** (REQUIRED):
   ```bash
   python create_bug.py --workspace-id 60 --data '{...}' --dry-run
   ```

6. **Ask for user confirmation**

7. **Create bug** (remove --dry-run):
   ```bash
   python create_bug.py --workspace-id 60 --data '{...}'
   ```

---

## Common PingCode URLs

### Quality Engineering Workspace (60)

```
https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3
https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005321/tasks?viewId=8
```

### Stability Engineering Workspace (25)

```
https://pingcode2.devops.xiaohongshu.com/my-space/25/0000001234/tasks?viewId=2
```

### Work Item Detail (Reference)

```
https://pingcode2.devops.xiaohongshu.com/work-item-detail/804880
https://pingcode2.devops.xiaohongshu.com/work-item-detail/804900
```

---

## Additional Resources

- **Main Documentation**: [SKILL.md](../../SKILL.md)
- **Detailed Guide**: [references/pingcode-guide.md](../../references/pingcode-guide.md)
- **URL Parsing Tests**: [test_url_parsing.py](test_url_parsing.py)

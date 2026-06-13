# PingCode Field Reference

Configuration system, field types, workspace-specific fields, and intelligent inference strategies.

---

## Configuration System

### File Location

`~/.pingcode-config.json` - Persists across sessions

### Structure (v2.0)

```json
{
  "version": "2.0",
  "workspaces": {
    "60": {
      "name": "质效研发",
      "formMeta": {
        "lastUpdated": "2026-03-12T21:53:50",
        "fields": {
          "priority": {
            "type": "SELECT",
            "fieldName": "优先级",
            "sampleOptions": [
              {"id": "000001", "label": "P0"},
              {"id": "000002", "label": "P1"},
              {"id": "000003", "label": "P2"},
              {"id": "000004", "label": "P3"}
            ],
            "totalOptions": 4
          }
        }
      },
      "lastCreated": {
        "timestamp": "2026-03-12T21:53:50",
        "name": "Bug标题",
        "owner": "user@xiaohongshu.com",
        "priority": {"id": "000003", "label": "P2"},
        "businessLine": {"id": "0000005320", "label": "codebase"}
      }
    }
  },
  "userEmail": "user@xiaohongshu.com"
}
```

**Key Improvements in v2.0**:
- ✅ Added `fieldName` (Chinese name) for dynamic mapping
- ✅ Only saves required fields (reduces file size from 14KB to 3-4KB)
- ✅ Multi-workspace isolation
- ✅ Template learning with `{id, label}` structure

---

## Field Types Reference

| Type | Data Format | Example |
|------|-------------|---------|
| STRING | String | `"Bug标题"` |
| SELECT | String (option ID) | `"000003"` |
| MULTI_SELECT | List[String] | `["0000010000"]` |
| TREE_SELECT | String (option ID) | `"0000005320"` |
| USER | String (email) | `"user@xiaohongshu.com"` |
| MULTI_USER | List[String] | `["user@xiaohongshu.com"]` |

---

## Workspace-Specific Fields

### Workspace 60 (质效研发) - 9 Required Fields

| Field | Type | Chinese Name | Example |
|-------|------|--------------|---------|
| name | STRING | 标题 | "修复登录崩溃" |
| owner | USER | 负责人 | "user@xiaohongshu.com" |
| priority | SELECT | 优先级 | "000003" (P2) |
| businessLine | TREE_SELECT | 业务方向 | "0000005320" (codebase) |
| technicalComplexity | SELECT | 技术复杂度 | "000003" (C2) |
| bugType | MULTI_SELECT | 缺陷分类 | ["0000010000"] (功能) |
| isNewFeatureBug | SELECT | 是否为新功能缺陷 | "000001" (是) |

### Workspace 25 (研效稳定性治理) - 11 Required Fields

All fields from Workspace 60, PLUS:

| Field | Type | Chinese Name | Example |
|-------|------|--------------|---------|
| discoveryStage | SELECT | 发现阶段 | "0000010000" (cc前) |
| softwarePlatform | SELECT | 缺陷发生端 | "000002" (iOS) |

---

## Intelligent Field Inference

Claude should infer field values from multiple sources:

### Inference Priority

1. **User explicit input** (highest)
2. **Context clues** (git, environment, Issue)
3. **Last used values** (`lastCreated`)
4. **Sample options** (`formMeta`)
5. **Defaults** (lowest)

### Examples

**`name` (Bug Title)**:
- User: "创建bug: 修复登录崩溃" → "修复登录崩溃"
- Git: "fix: 修复登录崩溃" → "修复登录崩溃" (remove prefix)

**`owner` (Bug Owner)**:
- Environment: `XHS_USER_EMAIL` → "user@xiaohongshu.com"
- Git author: `git config user.email`

**`priority` (Priority)**:
- User: "P1级别的bug" → "000002" (P1)
- Last used: `lastCreated.priority.id` → "000003" (P2)
- Default: "000003" (P2)

**`businessLine` (Business Line)**:
- Last used for same project: `lastCreated.businessLine.id`
- Match repo name to label: "codebase" repo → find option with label "codebase"
- Default: First option

**`softwarePlatform` (Workspace 25)**:
- User: "iOS端bug" → "000002" (iOS)
- Issue context: Sentry error from H5 → "000003" (H5)
- Ask user if unclear

---

## Template Learning

After each successful creation:
1. Script saves all field values to `lastCreated`
2. Each field saved as `{id, label}` (except STRING/USER fields)
3. Claude reads labels to understand what was used
4. Next creation reuses values intelligently

**Example Learning**:

```
First creation:
  businessLine: "0000000050" (质效研发) - default

Second creation (for codebase project):
  Claude: Searches sampleOptions, finds "codebase"
  businessLine: "0000005320" (codebase)

Third creation (for codebase again):
  Claude: Reads lastCreated.businessLine.label = "codebase"
  Claude: Same project, reuse!
  businessLine: "0000005320"
```

---


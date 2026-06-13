# PingCode Bug Creation Guide

Complete guide for creating PingCode bug work items with intelligent field inference.

## Table of Contents

1. [Overview](#overview)
2. [Quick Start](#quick-start)
3. [URL Auto-Parsing](#url-auto-parsing)
4. [Configuration System](#configuration-system)
5. [Field Types Reference](#field-types-reference)
6. [Workspace-Specific Fields](#workspace-specific-fields)
7. [Intelligent Field Inference](#intelligent-field-inference)
8. [Template Learning](#template-learning)
9. [Complete Workflows](#complete-workflows)
10. [API Reference](#api-reference)
11. [Troubleshooting](#troubleshooting)

---

## Overview

The PingCode bug creation system is designed to:
- ✅ Support multiple workspaces with different required fields
- ✅ Intelligently infer field values from context (git, environment, history)
- ✅ Learn from past creations to provide better defaults
- ✅ Minimize manual input while ensuring accuracy
- ✅ Work seamlessly with Claude AI for natural language interaction

### Key Features

**Multi-Workspace Support**:
- Each workspace has independent configuration
- Different workspaces have different required fields
- Example: Workspace 60 has 9 fields, Workspace 25 has 11 fields

**Dynamic Field Mapping**:
- Script reads required fields from API at initialization
- No hardcoded field lists
- Automatically adapts to workspace-specific requirements
- Field Chinese names dynamically read from API

**Template Learning**:
- Saves last-used values after each creation
- Stores both ID and human-readable label
- Claude can understand and reuse these values

**AI-Native Design**:
- Configuration is designed for AI (Claude) to read and understand
- Claude handles intelligent inference
- Script handles API communication only

---

## Quick Start

### First-Time Setup

**Method 1: URL Initialization (RECOMMENDED - Zero Learning Cost)**

```bash
# Set user email (usually pre-set in environment)
export XHS_USER_EMAIL=your@xiaohongshu.com

# Simply paste your current PingCode page URL
python scripts/pingcode/create_bug.py --init --url "https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3"

# Output:
# ℹ Extracted workspace_id from URL: 60
# ✓ Configuration initialized for workspace 60
```

**Method 2: Manual Workspace ID (Alternative)**

```bash
# If you know the workspace ID
python scripts/pingcode/create_bug.py --init --workspace-id 60
```

**Supported URL Formats**:
- My Space URL: `https://pingcode2.devops.xiaohongshu.com/my-space/{workspace_id}/{business_line_id?}/tasks?viewId={view_id}`
  - Example: `https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3`
  - Extracts: `workspace_id=60`, `business_line_id=0000005320`
- Work Item Detail URL: `https://pingcode2.devops.xiaohongshu.com/work-item-detail/{work_item_id}`
  - Example: `https://pingcode2.devops.xiaohongshu.com/work-item-detail/804880`
  - (Future use for referencing existing bugs)

**What initialization does**:
1. Parse URL to extract workspace_id (if --url provided)
2. Fetch form metadata from PingCode API
3. Save required fields and their Chinese names to `~/.pingcode-config.json`
4. Extract sample options (first 5) for SELECT fields
5. Create workspace-specific configuration

### Create Your First Bug

```bash
# Preview first (recommended)
python scripts/pingcode/create_bug.py --workspace-id 60 --data '{
  "name": "测试Bug",
  "owner": "your@xiaohongshu.com",
  "priority": "000003",
  "businessLine": "0000005320",
  "technicalComplexity": "000003",
  "bugType": ["0000010000"],
  "isNewFeatureBug": "000001"
}' --dry-run

# Create after confirmation
python scripts/pingcode/create_bug.py --workspace-id 60 --data '{
  "name": "测试Bug",
  "owner": "your@xiaohongshu.com",
  "priority": "000003",
  "businessLine": "0000005320",
  "technicalComplexity": "000003",
  "bugType": ["0000010000"],
  "isNewFeatureBug": "000001"
}'
```

---

## URL Auto-Parsing

### Overview

URL auto-parsing eliminates the need to remember or look up workspace IDs. Simply paste your current PingCode page URL during initialization, and the script automatically extracts the necessary IDs.

### Why URL Parsing?

**Before (Manual ID Entry)**:
```
Agent: "Please provide workspace ID"
User: "Um... let me check... I think it's 60?"  ❌ Friction
```

**After (URL Auto-Parsing)**:
```
Agent: "Please paste your PingCode URL"
User: [pastes] https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3
Script: Automatically extracts workspace_id=60  ✅ Zero friction
```

### Supported URL Formats

#### My Space URL (Most Common)

**Format**:
```
https://pingcode2.devops.xiaohongshu.com/my-space/{workspace_id}/{business_line_id?}/tasks?viewId={view_id}
                                              ├─────┬────┘ └──────┬───────┘
                                              workspace     business_line
                                                           (optional)
```

**Examples**:
```bash
# URL with business line ID
https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3
→ workspace_id: 60
→ business_line_id: 0000005320

# URL without business line ID
https://pingcode2.devops.xiaohongshu.com/my-space/85/tasks
→ workspace_id: 85
→ business_line_id: None
```

#### Work Item Detail URL

**Format**:
```
https://pingcode2.devops.xiaohongshu.com/work-item-detail/{work_item_id}
```

**Example**:
```bash
https://pingcode2.devops.xiaohongshu.com/work-item-detail/804880
→ work_item_id: 804880
→ (Currently not used for initialization, reserved for future features like referencing existing bugs)
```

### Usage

**Initialization with URL**:
```bash
python scripts/pingcode/create_bug.py --init --url "https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3"

# Output:
# ℹ Extracted workspace_id from URL: 60
# Initializing PingCode configuration...
# Workspace ID: 60
# ✓ Configuration initialized for workspace 60
```

**Parameter Priority**:
```bash
# Explicit --workspace-id takes precedence over URL
python scripts/pingcode/create_bug.py --init --workspace-id 60 --url "https://.../my-space/85/..."
# Uses workspace_id=60 (from --workspace-id parameter)

# If only URL provided, extracts from URL
python scripts/pingcode/create_bug.py --init --url "https://.../my-space/60/..."
# Uses workspace_id=60 (from URL)
```

**Error Handling**:
```bash
# Invalid domain
python scripts/pingcode/create_bug.py --init --url "https://invalid.com/my-space/60/tasks"
# ERROR: Invalid PingCode URL: https://invalid.com/my-space/60/tasks
# Expected format: https://pingcode2.devops.xiaohongshu.com/my-space/{workspace_id}/...

# Missing both --workspace-id and --url
python scripts/pingcode/create_bug.py --init
# ERROR: Please provide --workspace-id or --url for initialization
# Example with URL: python create_bug.py --init --url 'https://...'
# Example with ID:  python create_bug.py --init --workspace-id 60
```

### Implementation Details

**URL Parsing Function** (`pingcode_client.py:parse_pingcode_url()`):
```python
def parse_pingcode_url(url: str) -> Dict[str, Optional[str]]:
    """
    Parse PingCode URL and extract workspace_id and business_line_id

    Returns:
        {
            "workspace_id": str or None,
            "business_line_id": str or None,
            "url_type": "my-space" | "work-item-detail" | "unknown"
        }
    """
```

**Design Principles**:
1. **Initialization-only**: URL parsing is ONLY used during `--init` to extract workspace_id
2. **Bug creation uses local config**: After initialization, bug creation reads from `~/.pingcode-config.json`
3. **No URL required for creation**: Users don't need to provide URLs every time they create a bug
4. **Zero dependencies**: Uses Python standard library (`urllib.parse`, `re`)

### When to Use URL vs Workspace ID

| Scenario | Use URL | Use Workspace ID |
|----------|---------|------------------|
| **First-time initialization** | ✅ Recommended (zero learning cost) | ⚠️ Alternative (need to know ID) |
| **Creating bugs** | ❌ Not needed (reads from config) | ✅ Optional (defaults to first workspace) |
| **Multi-workspace setup** | ✅ Easy to switch (paste different URLs) | ✅ Can specify explicitly |

---


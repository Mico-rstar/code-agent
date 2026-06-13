# PingCode API Reference

Complete workflows, API endpoints, troubleshooting, and best practices.

---

## Complete Workflows

### First-Time User

```
1. User: "创建pingcode bug"
2. Agent: Checks config → not found
3. Agent: "需要初始化，请提供workspace ID"
4. User: "60"
5. Agent: Runs --init --workspace-id 60
6. Agent: "请提供Bug标题"
7. User: "修复登录崩溃"
8. Agent: Infers all fields, previews with --dry-run
9. Agent: "确认创建？"
10. User: "是"
11. Agent: Creates bug, shows URL
```

### Experienced User

```
1. User: "给codebase创建bug: 优化查询性能"
2. Agent: Reads config and lastCreated
3. Agent: Infers fields (reuses businessLine="codebase" from lastCreated)
4. Agent: Previews and asks confirmation
5. Agent: Creates bug
```

---

## API Reference

### Get Form Metadata

**POST** `/redpingcode/openapi/mcp/work_item/recommend_create_form`

```json
{
  "userEmail": "user@xiaohongshu.com",
  "workSpaceId": "60",
  "subTypeCode": "BUG_SUBTYPE_DEFAULT"
}
```

### Create Bug

**POST** `/redpingcode/openapi/mcp/work_item/create/local`

```json
{
  "userEmail": "user@xiaohongshu.com",
  "workSpaceId": "60",
  "subTypeId": 200,
  "workItemTypeKey": "bug",
  "formData": {
    "name": "Bug标题",
    "priority": "000003",
    ...
  }
}
```

---

## Troubleshooting

### Missing Configuration

```
ERROR: Configuration not found
```

**Solution**: Run `--init --workspace-id <id>`

### Workspace Not Configured

```
ERROR: Workspace 25 not found
```

**Solution**: Run `--init --workspace-id 25`

### Missing Required Field

```
ERROR: API Error: 系统异常
```

**Cause**: Not all required fields provided

**Solution**: Read `formMeta.fields` to see all required fields

### Invalid Field Value

```
ERROR: 该业务方向已被禁用
```

**Solution**: Choose valid option from `sampleOptions`

### JSON Parse Error

```
ERROR: Invalid JSON
```

**Solution**: Use proper JSON syntax with double quotes

---

## Best Practices

### For Claude AI

1. Always preview with `--dry-run` first
2. Read config carefully (formMeta + lastCreated)
3. Match semantically using labels
4. Reuse lastCreated when appropriate
5. Ask user when unsure
6. Explain inference sources in preview

### For Users

1. Initialize once per workspace
2. Provide context in bug title
3. Review previews before confirming
4. Trust learning after 2-3 creations
5. Re-init if PingCode fields change

---

## Summary

**Key Points**:
- ✅ Multi-workspace with dynamic field mapping
- ✅ AI-native design (Claude reads & infers)
- ✅ Template learning (id + label)
- ✅ Minimal user input
- ✅ High accuracy with preview + confirm

**Key Files**:
- `scripts/pingcode/create_bug.py`
- `scripts/pingcode/pingcode_client.py`
- `~/.pingcode-config.json`

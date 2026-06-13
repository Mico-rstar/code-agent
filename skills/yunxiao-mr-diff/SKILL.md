---
name: yunxiao-mr-diff
description: |
  获取云效（YunXiao）MR 的变更 diff，输出结构化 JSON 和可读摘要 Markdown。
  仅做数据获取，不做 review / fix / approve，适合作为下游 skill 的数据源。

  触发场景：
  - "获取这个 MR 的 diff"
  - "帮我拉一下这个 CR 的变更"
  - "给我这个 MR 的 diff JSON"
  - "查看 MR 改了哪些文件"
  - 其他需要以编程方式消费 MR diff 的场景（如 webhook 自动触发、CR review pipeline）

  平台：仅支持 yunxiao.devops.xiaohongshu.com
---

# yunxiao-mr-diff

## ⚠️ 调用规范（强制）

1. **必须执行 Python 脚本**，不得手动拼接 API 请求或用其他方式获取 diff：
   ```
   python3 scripts/get_mr_diff.py "<mr_url>" [output_dir]
   ```

2. **输出格式为纯 JSON**，不附加任何说明文字、前缀、总结：
   ```
   ✅ 直接输出 JSON 对象
   ❌ "以下是结果：{...}" 或 "获取成功，共 N 个文件..."
   ```

3. 读取脚本输出的最后一行（JSON 文件路径），用 `cat` 读取后直接返回内容。

---

## 快速使用

```
python3 scripts/get_mr_diff.py "https://yunxiao.devops.xiaohongshu.com/cr/details?mrId=664&projectId=19612"
```

输出路径默认 `/tmp/mr_diff_{mrId}/`，可通过第二个参数自定义。

## 输出 JSON 结构

```json
{
  "mr_id": "string",
  "project_id": "string",
  "project_name": "string",
  "mr_url": "string",
  "title": "string",
  "description": "string",
  "author": "string",
  "source_branch": "string",
  "target_branch": "string",
  "base_sha": "string",
  "head_sha": "string",
  "summary": {
    "total_files": "number",
    "added": "number",
    "modified": "number",
    "deleted": "number",
    "interface_changes": {
      "total": "number",
      "added": "number",
      "modified": "number",
      "removed": "number"
    }
  },
  "files": [
    {
      "path": "string",
      "old_path": "string | null",
      "change_type": "added | modified | deleted | renamed",
      "file_type": "frontend | android | ios | ios_pod | build | other",
      "stats": { "added_lines": "number", "removed_lines": "number" },
      "interface_changes": [
        {
          "type": "added | modified | removed",
          "kind": "function | prop | field | interface | bridge",
          "name": "string",
          "signature": "string"
        }
      ]
    }
  ]
}
```

## 鉴权

- `XHS_USER_EMAIL`：已预置，无需手动设置
- `GITLAB_TOKEN`：按优先级自动读取：
  1. 环境变量 `GITLAB_TOKEN`
  2. `~/.red/redInfo.json` 中的 `gitlab_token` / `gitlabToken`
  3. `~/.openclaw/workspace/USER.md` 中的 GitLab Token

## 脚本说明

- `scripts/get_mr_diff.py`：**唯一入口**，纯 Python 实现，无 shell 依赖
- `scripts/generate_mr_summary.py`：由主脚本内部调用，生成 Markdown 摘要

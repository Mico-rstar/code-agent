# Create Guide

创建云效 MR 的流程、API 接口说明和最佳实践。

## Migration Notice

⚠️ **Important**: `create_mr.sh` has been replaced with `create_mr.py` (Python implementation).

**What changed**:
- ✅ Simplified from 771 lines → ~380 lines (-53%)
- ✅ Uses new `/v2/cr/api/mr/create_cr` API (1 call instead of 8)
- ✅ Type-safe with dataclass models
- ✅ Supports PingCode work item binding
- ❌ Does NOT support: reviewers, squash, removeSourceBranch, enableAiCodeReview
  - **Workaround**: Configure these in YunXiao web UI after MR creation

## Create Process

### 1. 确保代码已就绪

在创建 MR 前，Agent 应检查：

```bash
cd $REPO_DIR

# 检查是否有未提交的改动
git status

# 检查是否有未推送的 commit
git log origin/$(git rev-parse --abbrev-ref HEAD)..HEAD --oneline
```

如果有未推送的 commit，提示用户先 push：
```bash
git push origin $(git rev-parse --abbrev-ref HEAD)
```

### 2. 预览 MR (推荐)

先用 `--dry-run` 预览：

```bash
python scripts/create_mr.py --target main --title "feat: xxx" --dry-run
```

展示给用户确认后再正式创建。

### 3. 创建 MR

```bash
# 基本用法（自动检测 repo、源分支，自动生成标题）
python scripts/create_mr.py --target main

# 指定标题
python scripts/create_mr.py --target main --title "feat: add new feature"

# 指定描述
python scripts/create_mr.py --target main --description "This PR adds..."

# 指定源分支
python scripts/create_mr.py --target main --source feature/my-branch

# 创建并绑定 PingCode 工作项（推荐）
python scripts/create_mr.py --target main --work-item-ids 805642,805643

# JSON 格式输出（方便程序解析）
python scripts/create_mr.py --target main --json
```

**参数说明**:
- `--target` (必需): 目标分支
- `--source`: 源分支（默认：当前分支）
- `--title`: MR 标题（默认：从 commits 自动生成）
- `--description`: MR 描述（默认：从 commits 自动生成）
- `--work-item-ids`: PingCode 工作项 ID，逗号分隔
- `--dry-run`: 预览模式
- `--json`: JSON 输出格式

### 4. 处理结果

**创建成功**：展示 MR 链接给用户
**创建失败**：展示错误信息，帮助用户排查

**JSON 输出格式**:
```json
{
  "success": true,
  "mrIid": "123",
  "projectId": "37706",
  "yunxiaoUrl": "https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=37706&mrId=9999",
  "gitlabUrl": "https://code.devops.xiaohongshu.com/group/project/-/merge_requests/123",
  "workItemIds": [805642, 805643]
}
```

## API 调用流程

### 新实现（create_mr.py）- 简化流程

`create_mr.py` 使用简化的 API，仅需 2 个调用：

```
本地 Git 仓库
    │
    ├── git remote get-url origin  →  解析 repo-path (如: liukai3/helloworld)
    ├── git rev-parse --abbrev-ref HEAD  →  获取 source-branch
    │
    ▼
YunXiao API (认证: useremail + impersonationtoken)
    │
    ├── 1. GET  /cr/api/openapi/crtool/search_by_path
    │         输入: repo-path → 输出: projectId
    │
    └── 2. POST /v2/cr/api/mr/create_cr
              输入: { sourceBranch, targetBranch, title, description,
                     projectId, workItemIds }
              输出: { mrIid, projectId, gitlabUrl, yunxiaoUrl, workItemIds }
```

**简化收益**:
- 从 8 个 API 调用减少到 2 个
- 响应时间更快
- 代码更简洁（771 行 → 380 行）

**功能限制**:
- ❌ 不支持 reviewers（评审人）
- ❌ 不支持 squash（合并提交）
- ❌ 不支持 removeSourceBranch（删除源分支）
- ❌ 不支持 enableAiCodeReview（AI 代码审查）

### 旧实现（create_mr.sh）- 完整流程（已弃用）

旧的 8 步流程（仅供参考）：

```
云效 Open API (认证: crbackend-open-api-header-token)
    │
    ├── 1. search_by_path → projectId
    ├── 2. search_branch → 验证源分支
    ├── 3. auto_complete_target_branch → 推荐目标分支
    ├── 4. search_branch → 验证目标分支
    ├── 5. query_cr_title_desc → 自动标题/描述
    ├── 6. query_config → 项目配置(squash等)
    ├── 7. query_rd_reviewers → 推荐评审人
    └── 8. create_cr → 创建 MR
```

## API 认证方式

### v2 API (create_cr, bind_work_items)

| Header | 说明 | 来源 |
|--------|------|------|
| `useremail` | 用户邮箱 | 环境变量 `XHS_USER_EMAIL` |
| `impersonationToken` | 用户 Token | 从 `~/.yunxiao_token` 读取 |

### Open API (search_by_path, 旧接口)

| Header | 说明 | 来源 |
|--------|------|------|
| `crbackend-open-api-header-token` | Open API Token | 配置中的 open_api_token |

Base URL: `https://yunxiao.devops.xiaohongshu.com`

## 创建 MR 核心接口

### POST /v2/cr/api/mr/create_cr（新 API）

**请求体：**
```json
{
  "sourceBranch": "feature/xxx",
  "targetBranch": "main",
  "title": "feat: add new feature",
  "description": "Feature description\n\nDetailed changes...",
  "projectId": "37706",
  "workItemIds": [805642, 805643]
}
```

**参数说明**:
- `sourceBranch`: 源分支名称（不含 `refs/heads/`）
- `targetBranch`: 目标分支名称
- `title`: MR 标题
- `description`: MR 描述（可以是多行）
- `projectId`: 项目 ID（从 `search_by_path` 获取）
- `workItemIds`: PingCode 工作项 ID 数组（可选）

**成功响应 data：**
```json
{
  "mrIid": "123",
  "projectId": "37706",
  "gitlabUrl": "https://code.devops.xiaohongshu.com/liukai3/helloworld/-/merge_requests/123",
  "yunxiaoUrl": "https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=37706&mrId=9999",
  "createTime": "2024-03-13T10:30:00Z",
  "workItemIds": [805642, 805643]
}
```

**功能限制**:
此 API 仅支持基本 MR 创建，以下功能不支持：
- ❌ `reviewers` - 评审人（需在 YunXiao 网页配置）
- ❌ `squash` - 合并提交（需在 YunXiao 网页配置）
- ❌ `removeSourceBranch` - 删除源分支（需在 YunXiao 网页配置）
- ❌ `enableAiCodeReview` - AI 代码审查（需在 YunXiao 网页配置）

### POST /v2/cr/api/mr/bind_work_items（绑定工作项）

用于后续绑定工作项到已有 MR。

**请求体：**
```json
{
  "projectId": "37706",
  "mrId": "9999",
  "workItemIds": [805644, 805645]
}
```

**成功响应**:
```json
{
  "success": true,
  "message": "Work items bound successfully"
}
```

**使用场景**:
- MR 创建时未绑定工作项
- 后续发现新的相关 bug
- 需要追加关联工作项

### GET /cr/api/openapi/crtool/search_by_path（查询项目 ID）

仍然使用旧的查询接口。

**请求参数**:
- `search`: repo path（如 `liukai3/helloworld`）

**成功响应**:
```json
{
  "data": {
    "id": 37706,
    "fullPath": "liukai3/helloworld",
    "name": "helloworld"
  }
}
```

---

## 旧 API 参考（已弃用）

### POST /cr/api/openapi/crtool/create_cr_for_agent（旧 API）

⚠️ **此接口已不再使用**，仅供参考。

**请求体特点**:
- 需要 8 个前置 API 调用准备数据
- 支持完整的高级功能（reviewers, squash 等）
- 请求体非常复杂（14+ 字段）

**重复创建（源→目标分支已有 open MR）：**
```json
{
  "success": false,
  "msg": "基于该分支的MR已经在存在，且处于open状态，请勿重复提交。MR iid:1232"
}
```

## 常见场景处理

| 场景 | Agent 处理 |
|------|-----------|
| 用户说"帮我创建MR" | 获取当前仓库目录，执行 `create_mr.sh` |
| 用户说"提MR到develop" | 加 `--target-branch develop` 参数 |
| 用户说"评审人选张三" | 转换为邮箱后加 `--reviewers` 参数 |
| 用户说"先让我确认" | 先 `--dry-run` 预览，确认后再创建 |
| MR 已存在 | 脚本自动返回已有 MR 链接 |
| 源分支未推送 | 提示用户先 `git push` |
| 代码有未提交改动 | 提示用户先 `git add && git commit` |

## Agent Safety Checklist

- [ ] 确认代码已提交 (`git status` 无 uncommitted changes)
- [ ] 确认代码已推送 (`git log origin/branch..HEAD` 无未推送 commit)
- [ ] 用 `--dry-run` 预览了 MR 信息
- [ ] 向用户确认了标题、目标分支、评审人
- [ ] 用户明确同意后才正式创建
- [ ] 创建后向用户展示了 MR 链接

## 错误排查

| 错误 | 原因 | 解决 |
|------|------|------|
| "不是一个 git 仓库" | --repo-dir 路径不对 | 指定正确的仓库目录 |
| "无法获取 git remote origin URL" | 仓库没有配置 remote | `git remote add origin <url>` |
| "仓库不存在" | repo-path 不正确 | 检查 remote URL |
| "远端源分支不存在" | 分支未推送 | `git push origin <branch>` |
| "MR 已存在" | 相同源→目标分支已有 open MR | 使用已有 MR |
| "Token 无效" | Open API Token 错误或过期 | 更换 Token |
| "缺少环境变量" | 未设置认证信息 | 设置 `YUNXIAO_OPEN_API_TOKEN` 和 `YUNXIAO_USER_EMAIL` |

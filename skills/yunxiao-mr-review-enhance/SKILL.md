---
name: yunxiao-mr-review-enhance
description: "云效 MR 深度 Review 增强版。粘贴 MR 链接，一句话触发，AI 自动完成：① 拉取 Diff ② 读取已有评论（避免重复指出）③ 全维度分析（SOLID、安全、质量、死代码）④ 将 P0–P3 分级评论精准提交到变更 Tab 代码行——全程无需手动操作。比普通 review 更深，比人工更快，评论直接落在代码行上可勾选「已解决」。触发词：「深度 review」「综合 review」「增强 review」「帮我增强 review 下这个」「把评论提交到代码行」「在 MR 代码行上发评论」「帮我把这些意见发到 MR 上」。不触发：「review 这个 MR」「看下这个 MR」「LGTM」——这些由 yunxiao-mr-review 处理。"
---

# 云效 MR 深度 Review（增强版·胶水层）

本 skill 是纯编排层，**不内置任何 review 逻辑**。所有步骤均 delegate 给底层 skill，底层 skill 更新后本 skill 自动跟进。

## 完整流程

```
Step 1  获取结构化 Diff        [可选，失败跳过]
Step 2  读取已有评论            [可选，失败跳过]
Step 3  深度代码分析            [必须]
Step 4  输出报告 + 预览评论     [必须，确认后才提交]
Step 5  在变更 Tab 代码行提交   [必须]
```

---

## Step 1：获取结构化 Diff

> 执行前先 read `yunxiao-mr-diff/SKILL.md` 获取完整流程。

从输出 JSON 提取：`source_branch` / `target_branch` / `base_sha` / `head_sha` / `files[].path`

**失败时**：从浏览器 MR 页面读取分支信息，跳到 Step 2。

---

## Step 2：读取已有评论（浏览器 DOM 方式）

> ⚠️ **不使用 `yunxiao-mr-comments` skill**：该 skill 的 API 方式存在 code 2004 鉴权问题（服务端校验 localStorage token 与 cookie token 一致性，纯 HTTP 请求无法通过）。

**直接用 `browser` 工具从页面 DOM 抓取评论**：

1. 用 `browser` 工具打开（或复用已打开的）MR 概览页：
   `https://yunxiao.devops.xiaohongshu.com/cr/details?mrId=<MR_ID>&projectId=<PROJECT_ID>&tab=general`

2. 执行以下 evaluate，从动态流 DOM 中提取评论文本：
   ```js
   () => {
     const els = document.querySelectorAll(
       '.note-body,.comment-body,.note-content,.discussion-body,[class*="note"],[class*="comment"]'
     );
     return Array.from(els).map(e => e.innerText).join('\n---\n');
   }
   ```

3. 从返回文本中提取人工评论（过滤 CodeWiz、包体积助手等机器人作者），整理为结构化列表。

**失败时**：跳过，直接进入 Step 3。

---

## Step 3：深度代码分析

> 执行前先 read `code-review-expert/SKILL.md` 获取完整 Workflow（Preflight → SOLID → Removal → Security → Quality → Output）。

**代码获取方式**：
- 优先用 Step 1 的结构化 diff JSON
- Step 1 失败时，先 read `yunxiao-mr-review/SKILL.md`，按其 Review Mode 做 git clone + `git diff $BASE_SHA..$HEAD_SHA`

**已有评论处理**：将 Step 2 读取的人工评论作为上下文，分析时跳过已被指出的问题。

---

## Step 4：输出报告 + 预览评论

严重级别沿用 `code-review-expert/SKILL.md` 的 Severity Levels 定义（P0 Critical / P1 High / P2 Medium / P3 Low）。

### 评论预览模板

展示所有拟发评论，等待用户明确确认后才提交：

```
📋 评论预览（共 N 条）

── 评论 1 ──
📍 位置：FileName.java 第 18 行（右侧新代码）
📝 内容：**`FileName.java`** · 🔴 问题标题 ...

──────────────
确认提交吗？（「确认」继续 / 「修改 N」调整第 N 条 / 「取消」终止）
```

### 评论正文格式（B+E 模板）

```markdown
**`FileName.java`** · 🔴 问题标题

一句话描述问题。

// 当前（错误）...
// 修复后...

🔴 **【必须修复】建议内容加粗突出。**
```

> P2 用 🟡【建议改进】，P3 用 🟢【可选优化】。

⚠️ **展示所有拟发评论，等待用户明确确认后才提交。**

---

## Step 5：在变更 Tab 代码行提交评论

> 详细浏览器操作见 `references/browser-comment-ops.md`（"在代码行上添加评论"章节）。

| 情况 | 操作 |
|---|---|
| 文件在 diff 中 | 在右侧 `diff-gutter-insert` 行的 `addDiffNote` 按钮点击 |
| 文件不在 diff 中 | 在 diff 第一个文件第一行添加，注明实际文件名 |
| 禁止在概览 tab 添加 | 概览评论无法勾选"已解决" |

---

## 依赖

### 外部 skill（按需读取）

| Skill | 用途 | 加载时机 |
|---|---|---|
| `yunxiao-mr-diff/SKILL.md` | Diff 获取流程 | Step 1 开始时 |
| `code-review-expert/SKILL.md` | 深度分析完整 Workflow | Step 3 开始时 |
| `yunxiao-mr-review/SKILL.md` | git clone / MR setup | Step 3（diff 获取失败时） |

### 本地 references

| 文件 | 用途 | 加载时机 |
|---|---|---|
| `references/browser-comment-ops.md` | 变更 tab 评论浏览器操作 | Step 5 |

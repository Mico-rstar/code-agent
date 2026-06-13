# 浏览器自动化：在 MR 变更 tab 提交评论

云效 diff 页面使用 vditor 编辑器，需通过 ClipboardEvent paste 注入内容。

## 在代码行上添加评论

```javascript
// 1. 找到目标行的右侧（新代码）addDiffNote 按钮
const rows = document.querySelectorAll('tr');
for (const row of rows) {
  if (row.innerText.includes('目标代码关键字')) {
    const tds = Array.from(row.querySelectorAll('td'));
    // 必须找右侧 insert 列，不能用左侧 delete 列
    const rightGutter = tds.find(td => td.className.includes('diff-gutter-insert'));
    const btn = rightGutter?.querySelector('[class*="addDiffNote"]');
    if (btn) { btn.scrollIntoView({block:'center'}); btn.click(); }
    break;
  }
}

// 2. 等待编辑框出现后填写内容（1500ms）
// 3. paste 内容
const ed = Array.from(document.querySelectorAll('[contenteditable=true]'))
  .find(e => {
    const r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && e.innerText.trim() === '';
  });
ed.focus();
const dt = new DataTransfer();
dt.setData('text/plain', `评论内容`);
ed.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true}));

// 4. 提交
Array.from(document.querySelectorAll('button'))
  .find(b => b.innerText.includes('提') && b.innerText.includes('交') && !b.disabled)
  ?.click();
```

## 漏改文件（不在 diff 中）的评论

在第一个 diff 文件的第一行添加：

```javascript
const rows = document.querySelectorAll('tr');
for (const row of rows) {
  // 找第一个有 addDiffNote 按钮的行
  const btn = row.querySelector('[class*="addDiffNote"]');
  if (btn) { btn.scrollIntoView({block:'center'}); btn.click(); break; }
}
```

## 删除评论（需确认弹窗）

```javascript
// 1. 触发删除
node.parentElement.click(); // 点"删除"文字节点

// 2. 弹窗出现后用 snapshot 找 ref，然后 click "确 定"
// browser snapshot → 找 tooltip 内 button "确 定" ref=eXX → act click ref
```

## 编辑评论

```javascript
// 1. 点"编辑"span
Array.from(document.querySelectorAll('span'))
  .filter(e => e.innerText.trim() === '编辑' && e.getBoundingClientRect().top > 0)
  [0].click();

// 2. 等待编辑框（1500ms），然后清空并 paste 新内容
const ed = Array.from(document.querySelectorAll('[contenteditable=true]'))
  .find(e => e.getBoundingClientRect().width > 0);
ed.focus();
ed.innerText = '';
// paste 新内容（同上）
```

## 常见问题

| 问题 | 原因 | 解决 |
|---|---|---|
| paste 后内容为空 | 编辑器未 focus | 先 `ed.focus()` 再 paste |
| 评论加在左侧删除行 | 找的是 `diff-gutter-delete` | 改为找 `diff-gutter-insert` |
| 确认弹窗找不到按钮 | 弹窗是 tooltip，用 snapshot ref | `browser snapshot` 找 `button "确 定"` |
| type 输入无效 | vditor 不响应 type | 用 ClipboardEvent paste |

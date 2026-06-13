#!/usr/bin/env python3
"""
generate_mr_summary.py - 从 mr_diff.json 生成结构化 mr_diff_summary.md
纯数据展示，不做风险判断，风险评估由下游 skill 负责。

用法：python3 generate_mr_summary.py <mr_diff.json> <output.md>
"""
import json, sys, os

def main():
    if len(sys.argv) < 3:
        print("Usage: generate_mr_summary.py <mr_diff.json> <output.md>", file=sys.stderr)
        sys.exit(1)

    json_path = sys.argv[1]
    out_path  = sys.argv[2]

    with open(json_path, encoding='utf-8') as f:
        data = json.load(f)

    files    = data['files']
    summary  = data['summary']
    iface    = summary.get('interface_changes', {})

    FLAG_MAP = {'added': '🆕', 'deleted': '🗑️', 'modified': '✏️', 'renamed': '🔀'}
    TYPE_ICON = {'added': '✅', 'removed': '❌', 'modified': '⚠️'}

    def flag(ct):
        return FLAG_MAP.get(ct, '?')

    lines = []
    lines.append("# MR Diff — " + data['title'])
    lines.append("")
    lines.append("> MR #" + data['mr_id'] + " | " + data['source_branch'] + " → " + data['target_branch'] + " | 作者：" + data['author'])
    lines.append("> 链接：" + data['mr_url'])
    lines.append("")

    # ── 变更概览 ──────────────────────────────────────────────
    lines.append("## 变更概览")
    lines.append("")
    lines.append("| 指标 | 数值 |")
    lines.append("| ---- | ---- |")
    lines.append("| 变更文件数 | " + str(summary['total_files']) + " |")
    lines.append("| 新增 / 修改 / 删除 | " + str(summary['added']) + " / " + str(summary['modified']) + " / " + str(summary['deleted']) + " |")
    lines.append("| 接口变更总数 | " + str(iface.get('total', 0)) + " |")
    lines.append("| 函数新增 / 修改 / 删除 | " + str(iface.get('added', 0)) + " / " + str(iface.get('modified', 0)) + " / " + str(iface.get('removed', 0)) + " |")
    lines.append("")

    # ── 有接口变更的文件（重点关注） ──────────────────────────
    iface_files = [f for f in files if f.get('interface_changes')]
    if iface_files:
        lines.append("## 接口变更文件")
        lines.append("")
        for fi in iface_files:
            ic = fi.get('interface_changes', [])
            removed  = [x for x in ic if x['type'] == 'removed']
            modified = [x for x in ic if x['type'] == 'modified']
            added    = [x for x in ic if x['type'] == 'added']
            bridge   = [x for x in ic if x['kind'] == 'bridge']

            stats_parts = []
            if removed:  stats_parts.append("❌ 删除 " + str(len(removed)))
            if modified: stats_parts.append("⚠️ 修改 " + str(len(modified)))
            if added:    stats_parts.append("✅ 新增 " + str(len(added)))
            if bridge:   stats_parts.append("🌉 bridge " + str(len(bridge)))
            stats_str = "  `" + " | ".join(stats_parts) + "`" if stats_parts else ""

            lines.append("### " + flag(fi['change_type']) + " `" + fi['path'] + "`" + stats_str)
            lines.append("")

            # removed/modified 优先，再展示 added
            for x in removed + modified + added:
                if x['kind'] == 'bridge':
                    continue  # bridge 单独列
                icon = TYPE_ICON.get(x['type'], '?')
                lines.append("- " + icon + " `[" + x['type'] + "]` [" + x['kind'] + "] `" + x['name'] + "` — `" + x['signature'][:120] + "`")

            if bridge:
                lines.append("")
                lines.append("**Bridge：**")
                for x in bridge:
                    icon = TYPE_ICON.get(x['type'], '?')
                    lines.append("- " + icon + " `[" + x['type'] + "]` `" + x['name'][:80] + "`")
            lines.append("")

    # ── 变更文件完整列表 ──────────────────────────────────────
    lines.append("## 变更文件列表")
    lines.append("")
    lines.append("| 状态 | 文件 | 类型 | 接口变更 | +行 | -行 |")
    lines.append("| ---- | ---- | ---- | -------- | ---- | ---- |")
    for fi in files:
        ic = fi.get('interface_changes', [])
        iface_count = len(ic)
        if iface_count:
            parts = []
            r = sum(1 for x in ic if x['type'] == 'removed')
            m = sum(1 for x in ic if x['type'] == 'modified')
            a = sum(1 for x in ic if x['type'] == 'added')
            if r: parts.append(str(r) + "❌")
            if m: parts.append(str(m) + "⚠️")
            if a: parts.append(str(a) + "✅")
            iface_str = str(iface_count) + " (" + "/".join(parts) + ")"
        else:
            iface_str = "—"
        lines.append(
            "| " + flag(fi['change_type']) + " " + fi['change_type'] +
            " | `" + fi['path'] + "`" +
            " | " + fi.get('file_type', '') +
            " | " + iface_str +
            " | +" + str(fi['stats']['added_lines']) +
            " | -" + str(fi['stats']['removed_lines']) + " |"
        )

    with open(out_path, 'w', encoding='utf-8') as fout:
        fout.write('\n'.join(lines))

    print("[MD]   " + out_path, file=sys.stderr)

if __name__ == '__main__':
    main()

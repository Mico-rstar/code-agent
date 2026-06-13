#!/usr/bin/env python3
"""
get_mr_diff.py - 获取云效 MR 的完整 diff 信息

用法：
    python3 get_mr_diff.py <mr_url> [output_dir]

示例：
    python3 get_mr_diff.py "https://yunxiao.devops.xiaohongshu.com/cr/details?mrId=664&projectId=19612"
    python3 get_mr_diff.py "https://yunxiao.devops.xiaohongshu.com/cr/details?mrId=664&projectId=19612" /tmp/my_output

输出（到 output_dir，默认 /tmp/mr_diff_{mrId}/）：
    mr_diff.json        - 结构化数据，供下游 skill 消费
    mr_diff_summary.md  - 人类可读摘要

依赖：python3 标准库 + urllib（无需 requests）
环境变量：
    XHS_USER_EMAIL  - 已预置，不需要手动设置
    GITLAB_TOKEN    - 可选，自动从 ~/.red/redInfo.json 或 USER.md 读取
"""

import json
import os
import re
import sys
import urllib.request
import urllib.parse
from pathlib import Path


# ─── 日志 ────────────────────────────────────────────────────

def log(level, msg):
    colors = {'INFO': '\033[34m', 'SUCCESS': '\033[32m', 'WARN': '\033[33m', 'ERROR': '\033[31m'}
    reset = '\033[0m'
    print(f"{colors.get(level, '')}[{level}]{reset} {msg}", file=sys.stderr)


# ─── HTTP 工具 ───────────────────────────────────────────────

def http_get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='replace')
        raise RuntimeError(f"HTTP {e.code} {e.reason}: {body}")


# ─── Token 解析 ──────────────────────────────────────────────

def resolve_gitlab_token():
    token = os.environ.get('GITLAB_TOKEN', '')
    if token:
        return token

    red_info = Path.home() / '.red' / 'redInfo.json'
    if red_info.exists():
        try:
            data = json.loads(red_info.read_text())
            token = data.get('gitlab_token') or data.get('gitlabToken') or ''
            if token:
                return token
        except Exception:
            pass

    user_md = Path.home() / '.openclaw' / 'workspace' / 'USER.md'
    if user_md.exists():
        text = user_md.read_text()
        m = re.search(r'GitLab Token[^\n]*\n.*?([A-Za-z0-9_\-]{20,})', text)
        if m:
            return m.group(1)

    return ''


# ─── URL 解析 ────────────────────────────────────────────────

def parse_mr_url(url):
    params = dict(urllib.parse.parse_qs(urllib.parse.urlparse(url).query))
    project_id = (params.get('projectId') or [''])[0]
    mr_id = (params.get('mrId') or [''])[0]
    if not project_id or not mr_id:
        raise ValueError(f"Cannot extract projectId or mrId from URL: {url}")
    return project_id, mr_id


# ─── 文件类型分类 ────────────────────────────────────────────

def classify_file(path):
    if path.endswith(('.tsx', '.ts', '.jsx', '.js')):
        return 'frontend'
    elif path.endswith(('.kt', '.java')):
        return 'android'
    elif path.endswith(('.swift', '.m', '.h')):
        return 'ios'
    elif 'build.gradle' in path or path.endswith('.gradle'):
        return 'build'
    elif path.endswith('.rb') or 'Podfile' in path:
        return 'ios_pod'
    return 'other'


# ─── 接口变更提取 ────────────────────────────────────────────

PATTERNS = {
    'frontend': re.compile(
        r'^[+-]\s*(?:export\s+)?(?:async\s+)?'
        r'(?:function\s+(\w+)|const\s+(\w+)\s*=\s*(?:async\s*)?\(|(\w+)\s*\([^)]*\)\s*(?::\s*[\w<>]+)?\s*\{)'
    ),
    'android': re.compile(r'^[+-]\s*(?:override\s+)?(?:\w+\s+)*fun\s+(\w+)\s*\('),
    'ios': re.compile(r'^[+-]\s*[-+]\s*\([\w\s*]+\)\s*(\w+)'),
}

PROP_PATTERNS = {
    'frontend_prop':   re.compile(r'^[+-]\s+(\w+)\??\s*:\s*(.+)'),
    'frontend_iface':  re.compile(r'^[+-]\s*(?:export\s+)?(?:interface|type)\s+(\w+)'),
    'android_field':   re.compile(r'^[+-]\s*(?:val|var)\s+(\w+)\s*:\s*(.+?)(?:\s*=.*)?$'),
}

BRIDGE_RE = re.compile(r'@ReactMethod|RCT_EXPORT_METHOD|@ReactProp|@NativeMethod')


def _priority(t):
    return 2 if t == 'modified' else 1


def extract_interface_changes(diff_text, file_type):
    """提取接口变更，去重，(kind, name) 为唯一 key"""
    iface_map = {}

    def upsert(kind, name, change_type, signature):
        key = (kind, name)
        existing = iface_map.get(key)
        if not existing or _priority(change_type) > _priority(existing['type']):
            iface_map[key] = {'type': change_type, 'kind': kind, 'name': name, 'signature': signature}

    pattern = PATTERNS.get(file_type)
    fn_seen = {}

    for line in diff_text.split('\n'):
        if not line or line[0] not in ('+', '-') or line.startswith('+++') or line.startswith('---'):
            continue
        change_type = 'added' if line[0] == '+' else 'removed'
        content = line[1:].strip()

        # 函数提取
        if pattern:
            m = pattern.match(line)
            if m:
                name = next((g for g in m.groups() if g), None)
                if name:
                    if name in fn_seen:
                        fn_seen[name]['type'] = 'modified'
                    else:
                        fn_seen[name] = {'type': change_type, 'name': name, 'signature': content}

        # 属性/字段/接口提取
        if file_type == 'frontend':
            m = PROP_PATTERNS['frontend_prop'].match(line)
            if m and not content.startswith('//'):
                upsert('prop', m.group(1), change_type, content)
            m = PROP_PATTERNS['frontend_iface'].match(line)
            if m:
                upsert('interface', m.group(1), change_type, content)
        elif file_type == 'android':
            m = PROP_PATTERNS['android_field'].match(line)
            if m:
                upsert('field', m.group(1), change_type, content)

        # Bridge 检测
        if BRIDGE_RE.search(line):
            upsert('bridge', content[:80], change_type, content)

    # 合并函数结果
    for fn in fn_seen.values():
        upsert('function', fn['name'], fn['type'], fn['signature'])

    return list(iface_map.values())


# ─── 主逻辑 ──────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 get_mr_diff.py <mr_url> [output_dir]", file=sys.stderr)
        sys.exit(1)

    mr_url = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else None

    # 解析 URL
    project_id, mr_id = parse_mr_url(mr_url)
    if not output_dir:
        output_dir = f"/tmp/mr_diff_{mr_id}"
    os.makedirs(output_dir, exist_ok=True)

    log('INFO', f"MR: #{mr_id} (project: {project_id})")
    log('INFO', f"Output: {output_dir}")

    # Token
    user_email = os.environ.get('XHS_USER_EMAIL', '')
    gitlab_token = resolve_gitlab_token()
    if not gitlab_token:
        log('ERROR', "GITLAB_TOKEN not found. Set env var or add to ~/.red/redInfo.json")
        sys.exit(1)

    # Step 1: 云效元数据
    log('INFO', "Fetching MR metadata from Yunxiao...")
    meta = http_get(
        f"https://yunxiao.devops.xiaohongshu.com/v3/cr/api/merge_request/metadata"
        f"?projectId={project_id}&mrId={mr_id}",
        headers={"useremail": user_email}
    )
    if not meta.get('success'):
        log('ERROR', f"Failed to fetch MR metadata: {meta}")
        sys.exit(1)

    data = meta['data']
    mr_title     = data.get('title', '')
    mr_desc      = data.get('description', '')
    source_branch = data.get('sourceBranch', '')
    target_branch = data.get('targetBranch', '')
    project_name  = data.get('sourceProjectName', '')
    base_sha      = (data.get('diffRefs') or {}).get('baseSha', '')
    head_sha      = (data.get('diffRefs') or {}).get('headSha', '')
    author        = (data.get('author') or {}).get('name', 'unknown')

    log('SUCCESS', f"MR: {mr_title}")
    log('INFO', f"Branch: {source_branch} → {target_branch}")
    log('INFO', f"Diff: {base_sha}..{head_sha}")

    # Step 2: GitLab diff
    log('INFO', "Fetching diff from GitLab...")
    gitlab_host = "code.devops.xiaohongshu.com"
    changes_data = http_get(
        f"https://{gitlab_host}/api/v4/projects/{project_id}/merge_requests/{mr_id}/changes",
        headers={"PRIVATE-TOKEN": gitlab_token}
    )
    changes = changes_data.get('changes', [])
    if not changes:
        log('ERROR', "No changes found or GitLab API error")
        sys.exit(1)

    log('SUCCESS', f"Got {len(changes)} changed files")

    # 保存原始 changes
    changes_file = os.path.join(output_dir, 'changes_raw.json')
    with open(changes_file, 'w') as f:
        json.dump(changes, f, ensure_ascii=False, indent=2)

    # Step 3: 静态分析
    log('INFO', "Analyzing diff...")
    result_files = []
    added_count = modified_count = deleted_count = 0

    for change in changes:
        new_path  = change.get('new_path') or change.get('old_path', '')
        old_path  = change.get('old_path', '')
        diff_text = change.get('diff', '')

        if change.get('new_file'):
            change_type = 'added';    added_count += 1
        elif change.get('deleted_file'):
            change_type = 'deleted';  deleted_count += 1
        elif change.get('renamed_file'):
            change_type = 'renamed';  modified_count += 1
        else:
            change_type = 'modified'; modified_count += 1

        file_type = classify_file(new_path)
        interface_changes = extract_interface_changes(diff_text, file_type)

        added_lines   = sum(1 for l in diff_text.split('\n') if l.startswith('+') and not l.startswith('+++'))
        removed_lines = sum(1 for l in diff_text.split('\n') if l.startswith('-') and not l.startswith('---'))

        result_files.append({
            'path': new_path,
            'old_path': old_path if old_path != new_path else None,
            'change_type': change_type,
            'file_type': file_type,
            'stats': {'added_lines': added_lines, 'removed_lines': removed_lines},
            'interface_changes': interface_changes,
        })

    # 汇总
    all_iface = [ic for f in result_files for ic in f['interface_changes']]
    output = {
        'mr_id': mr_id,
        'project_id': project_id,
        'project_name': project_name,
        'mr_url': mr_url,
        'title': mr_title,
        'description': mr_desc,
        'author': author,
        'source_branch': source_branch,
        'target_branch': target_branch,
        'base_sha': base_sha,
        'head_sha': head_sha,
        'summary': {
            'total_files': len(result_files),
            'added': added_count,
            'modified': modified_count,
            'deleted': deleted_count,
            'interface_changes': {
                'total':    len(all_iface),
                'added':    sum(1 for ic in all_iface if ic['type'] == 'added'),
                'modified': sum(1 for ic in all_iface if ic['type'] == 'modified'),
                'removed':  sum(1 for ic in all_iface if ic['type'] == 'removed'),
            }
        },
        'files': result_files,
    }

    # Step 4: 写出 JSON
    json_path = os.path.join(output_dir, 'mr_diff.json')
    with open(json_path, 'w') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    log('INFO', f"[JSON] {json_path}")

    # Step 5: 生成摘要 MD
    summary_path = os.path.join(output_dir, 'mr_diff_summary.md')
    script_dir = os.path.dirname(os.path.abspath(__file__))
    summary_script = os.path.join(script_dir, 'generate_mr_summary.py')
    if os.path.exists(summary_script):
        import subprocess
        subprocess.run(['python3', summary_script, json_path, summary_path], check=False)
        log('INFO', f"[MD]   {summary_path}")

    log('SUCCESS', "Done!")

    # 输出 JSON 路径（供调用方捕获）
    print(json_path)


if __name__ == '__main__':
    main()

# Troubleshooting Guide

Common issues and solutions for YunXiao MR review workflow.

## Table of Contents

- [Authentication Issues](#authentication-issues)
- [Git Repository Issues](#git-repository-issues)
- [Dependency Issues](#dependency-issues)
- [API Issues](#api-issues)
- [Performance Issues](#performance-issues)
- [Common Workflows](#common-workflows)

## Authentication Issues

### Error: Missing Environment Variables
```
AUTH_COOKIES or YUNXIAO_USER_EMAIL not set
```

**Solution:**
The Agent must set these environment variables before running the script:
```bash
export AUTH_COOKIES="common-internal-access-token-prod=<your-token>"
export YUNXIAO_USER_EMAIL="<your-email>@xiaohongshu.com"
```

Get the token from the data-fe-sso skill or from browser cookies.

## Git Repository Issues

### Error: Repository Clone Failed
```
Failed to clone repository: git@code.devops.xiaohongshu.com:ee/project.git
```

**Solution:**
```bash
ssh-keygen -t rsa -b 4096 -C "your.email@xiaohongshu.com"
cat ~/.ssh/id_rsa.pub
ssh -T git@code.devops.xiaohongshu.com
```

### Error: Permission Denied
```
Permission denied (publickey)
```

**Solution:**
```bash
ssh-add ~/.ssh/id_rsa
ssh-add -l
ssh -v git@code.devops.xiaohongshu.com
```

### Error: Worktree Creation Failed
```
Failed to create worktree for branch: feature-branch
```

**Common Causes:**
1. Branch doesn't exist remotely or locally
2. Network timeout during worktree creation
3. Git operation failed

**Solution:**
```bash
# Verify branch exists
cd $MAIN_REPO_DIR
git fetch origin
git branch -a | grep feature-branch

# Try manual worktree creation
git worktree add .worktrees/mr-test origin/feature-branch

# If branch doesn't exist, check MR source branch is correct
```

### Error: Worktree Already Locked
```
Another process is creating worktree for MR #1234
```

**Solution:**
```bash
# Check if another process is actually running
ps aux | grep setup_mr_worktree

# If no process found, remove stale lock
cd $MAIN_REPO_DIR
rm -rf .worktrees/.lock-mr-1234

# Retry setup
./scripts/setup_mr_worktree.sh "<mr_url>"
```

### Error: Stale Worktree Directory
```
Removing stale worktree directory
```

**This is normal** - the script automatically detects and cleans up stale worktrees. If you see repeated failures:

**Solution:**
```bash
# Manual cleanup
cd $MAIN_REPO_DIR
git worktree prune
rm -rf .worktrees/mr-*

# Retry setup
./scripts/setup_mr_worktree.sh "<mr_url>"
```

### Error: Uncommitted Changes in Worktree
```
Worktree has uncommitted changes: mr-1234
```

**Solution:**
```bash
cd $WORKTREE_DIR

# Option 1: Commit changes
git add .
git commit -m "Review fixes"
git push origin <branch>

# Option 2: Discard changes
git reset --hard HEAD

# Option 3: Force remove (loses changes)
cd $MAIN_REPO_DIR
git worktree remove .worktrees/mr-1234 --force
```

## Dependency Issues

### Error: Command Not Found
```
jq: command not found
```

**Solution:**
```bash
brew install git curl jq
```

## API Issues

### Error: 403 Forbidden
```
{"code": 403, "msg": "Insufficient permissions"}
```

**Solution:**
- Verify you have read access to the project
- Check MR ID and Project ID are correct

### Error: 404 Not Found  
```
{"code": 404, "msg": "Resource not found"}
```

**Solution:**
```bash
PROJECT_ID=$(echo "$url" | grep -o 'projectId=[0-9]*' | cut -d'=' -f2)
MR_ID=$(echo "$url" | grep -o 'mrId=[0-9]*' | cut -d'=' -f2)
echo "Project: $PROJECT_ID, MR: $MR_ID"
```

### Error: Rate Limited
```
{"code": 429, "msg": "Too many requests"}
```

**Solution:**
```bash
sleep 2
```

## Worktree Management Issues

### Error: Insufficient Disk Space
```
Insufficient disk space (450MB available, 500MB required)
```

**Solution:**
```bash
# Check disk usage
df -h $OPENCLAW_WORKSPACE

# Cleanup stale worktrees
./scripts/cleanup_worktrees.sh --stale 7

# Or remove all worktrees
./scripts/cleanup_worktrees.sh --all
```

### List All Worktrees
```bash
# See all existing worktrees with status and age
./scripts/cleanup_worktrees.sh --list
```

Output shows:
- MR ID and path
- Status (active/stale)
- Age (days since last modification)

### Parallel Reviews Not Working

If you want to review multiple MRs simultaneously:

**Solution:**
```bash
# Use worktree mode for each MR
./scripts/setup_mr_worktree.sh "<mr_url_1>"
./scripts/setup_mr_worktree.sh "<mr_url_2>"

# Each creates isolated workspace
cd .worktrees/mr-1234  # Review first MR
cd .worktrees/mr-5678  # Review second MR
```

**Note:** Legacy `setup_mr.sh` does NOT support parallel reviews (branch switching conflicts).

## Performance Issues

### Large Repository Clones

The setup script clones the full repository. For large repos, consider:
- Using `--depth 1` for shallow clone (modify script if needed)
- Cloning only the source branch
- Using existing local clones when available (script already checks this)

### Worktree Performance

**Worktree mode is faster for subsequent reviews:**
- First-time: ~10s (clone repository)
- Subsequent: ~1s (create worktree, 50% faster than branch checkout)
- Cleanup: ~0.5s (remove worktree)

**Disk Usage:**
- Main repo: 1x repository size
- Per worktree: ~0.1x repository size (working files only)
- Metadata: negligible

## Common Workflows

### Test API Access
```bash
curl "https://yunxiao.devops.xiaohongshu.com/v3/cr/api/merge_request/metadata?projectId=194&mrId=29556" \
  -H "Cookie: $AUTH_COOKIES" \
  -H "useremail: $YUNXIAO_USER_EMAIL"
```

Expected response:
```json
{"success": true, "data": {...}}
```

### Test Git Access
```bash
ssh -T git@code.devops.xiaohongshu.com
# Should return: Welcome to GitLab...
```

### Verify Setup Script Output

**Worktree Mode:**
After running `setup_mr_worktree.sh`, verify the output contains:
- MR Info (ID, title, description)
- Worktree path (`.worktrees/mr-<id>`)
- Main repository path (untouched)
- Branch info
- Diff refs (base/head/start SHA)
- Next steps commands

**Legacy Mode:**
After running `setup_mr.sh`, verify the output contains:
- MR Info (title, description)
- Repository path
- Branch info
- Diff refs (base/head/start SHA)

### Manual Worktree Operations

```bash
# List all worktrees (git command)
cd $MAIN_REPO_DIR
git worktree list

# Create worktree manually
git worktree add .worktrees/mr-test origin/feature-branch

# Remove worktree manually
git worktree remove .worktrees/mr-test

# Prune stale worktree metadata
git worktree prune
```

### Cleanup Maintenance Schedule

Recommended periodic maintenance:

```bash
# Weekly: Remove worktrees older than 7 days
./scripts/cleanup_worktrees.sh --stale 7

# Monthly: List and audit all worktrees
./scripts/cleanup_worktrees.sh --list

# Before disk full: Remove all worktrees
./scripts/cleanup_worktrees.sh --all
```

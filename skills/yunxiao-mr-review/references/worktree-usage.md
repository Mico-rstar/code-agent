# Worktree Usage Guide

Detailed guide for using git worktree mode in MR reviews.

## Choosing Between Scripts

### Use Worktree Mode (`setup_mr_worktree.sh`) when:
- ✅ User is actively working on code (protects their workspace)
- ✅ Need to review multiple MRs simultaneously
- ✅ Want clean separation between reviews
- ✅ Default choice for all new reviews

### Use Legacy Mode (`setup_mr.sh`) when:
- ⚠️ Worktree mode encounters issues (rare)
- ⚠️ Testing backward compatibility
- ⚠️ Explicitly requested by user

## Worktree Mode Details

### Advantages
- ✅ Complete workspace isolation - user's main workspace never touched
- ✅ Parallel MR reviews - review multiple MRs simultaneously
- ✅ No branch switching - no need to stash uncommitted changes
- ✅ Clean separation - each MR in its own directory
- ✅ Easy cleanup - simple removal without affecting main workspace

### Example Workflow
```
User working on: feature-branch (with uncommitted changes)
Agent runs: setup_mr_worktree.sh <url>

Main Repository:
  Path: /workspace/repo
  Branch: feature-branch (unchanged)
  Status: Your work untouched

Worktree Created:
  Path: /workspace/repo/.worktrees/mr-1234
  Branch: mr-source-branch
  Status: Isolated workspace for review

Final state: User still on feature-branch, uncommitted work intact
```

### Safety Features

**1. Complete Workspace Isolation:**
- User's main workspace is never modified
- No branch switching - your current work is untouched
- No stashing needed - uncommitted changes remain safe
- Multiple concurrent reviews - work on several MRs simultaneously
- Clean separation - each MR in isolated `.worktrees/mr-<id>` directory

**2. Automatic Conflict Prevention:**
- Lock mechanism prevents concurrent operations on same MR
- Disk space validation before creating worktree
- Stale worktree detection and cleanup
- Safe reuse of existing worktrees with updates

**3. Easy Cleanup:**
- Remove specific MR: `cleanup_worktrees.sh --mr <id>`
- Remove all worktrees: `cleanup_worktrees.sh --all`
- Remove stale (7+ days): `cleanup_worktrees.sh --stale 7`
- List all worktrees: `cleanup_worktrees.sh --list`

## Cleanup Worktrees

The `cleanup_worktrees.sh` script manages worktree lifecycle:

### List all worktrees
```bash
scripts/cleanup_worktrees.sh --list
```

Output shows MR ID, path, status (active/stale), and age:
```
MR Worktrees in: /workspace/repo
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MR ID           Path                      Status          Age
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#1234           .worktrees/mr-1234        active          2d ago
#5678           .worktrees/mr-5678        stale           8d ago
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Total: 2 worktree(s)
```

### Remove specific MR worktree
```bash
scripts/cleanup_worktrees.sh --mr 1234
```

### Remove stale worktrees (older than 7 days)
```bash
scripts/cleanup_worktrees.sh --stale 7
```

### Remove all worktrees
```bash
scripts/cleanup_worktrees.sh --all
```

### Safety Features
- Detects uncommitted changes before removal
- Provides clear instructions if changes exist
- Force removal fallback for stuck worktrees
- Auto-prunes stale git metadata

### Best Practices
1. Cleanup worktree after successful MR review/fix
2. Run periodic cleanup to prevent disk bloat: `--stale 7`
3. Check `--list` before cleanup to verify what will be removed
4. Commit or discard changes before cleanup to avoid warnings

### Example Workflow
```bash
# Review MR
./scripts/setup_mr_worktree.sh "<mr_url>"
cd .worktrees/mr-1234
# ... perform review ...

# Cleanup after done
./scripts/cleanup_worktrees.sh --mr 1234

# Weekly maintenance
./scripts/cleanup_worktrees.sh --stale 7
```

## Legacy Mode Details

The original `setup_mr.sh` script includes automatic protection:

### Auto-Stash Uncommitted Changes
- Detects uncommitted changes in existing repository
- Automatically stashes changes before checkout
- Preserves your work without manual intervention
- Provides stash message with timestamp for easy identification

### Auto-Restore Original Branch
- Records which branch you were on before script execution
- Switches to MR source branch for data fetching
- Automatically switches back to your original branch when done
- Ensures your workflow is not disrupted

### Auto-Stash Example
```
[WARN] Repository has uncommitted changes, auto-stashing...
Saved working directory and index state...
[SUCCESS] Changes stashed. To restore later: git stash pop
```

### To restore stashed changes
```bash
cd $REPO_DIR
git stash list          # View stashed changes
git stash pop           # Restore latest stash
```

**Note:** While legacy mode provides protection, worktree mode is recommended for better isolation and non-invasive operation.

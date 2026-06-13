#!/usr/bin/env python3
"""
Git Worktree Management for YunXiao MR Review

Manages isolated git worktrees for code review of YunXiao merge requests.
Replaces bash worktree scripts with Python implementation.

Commands:
- create: Create worktree for MR review
- list: List all worktrees
- cleanup: Remove worktrees
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, List
from urllib.parse import urlparse, parse_qs

# Import YunXiaoClient
from yunxiao_client import YunXiaoClient


@dataclass
class WorktreeMetadata:
    """Metadata stored in .worktree.json"""
    mr_id: str
    project_id: str
    source_branch: str
    target_branch: str
    mr_title: str
    mr_url: str
    created_at: str
    worktree_path: str


class WorktreeManager:
    """Manages git worktrees for MR review"""

    def __init__(self, workspace_dir: str = None):
        """
        Initialize worktree manager

        Args:
            workspace_dir: Base workspace directory (default: ~/.openclaw/workspace)
        """
        self.workspace_dir = Path(workspace_dir or os.getenv("OPENCLAW_WORKSPACE", os.path.expanduser("~/.openclaw/workspace")))
        self.user_email = os.getenv("XHS_USER_EMAIL")

        if not self.user_email:
            print("ERROR: XHS_USER_EMAIL environment variable is not set")
            print("Please set it using: export XHS_USER_EMAIL='your@email.com'")
            sys.exit(1)

    def _parse_mr_url(self, mr_url: str) -> tuple[str, str]:
        """
        Parse MR URL to extract project_id and mr_id

        Args:
            mr_url: YunXiao MR URL

        Returns:
            (project_id, mr_id) tuple
        """
        # Extract query parameters
        parsed = urlparse(mr_url)
        params = parse_qs(parsed.query)

        project_id = params.get("projectId", [None])[0]
        mr_id = params.get("mrId", [None])[0]

        if not project_id or not mr_id:
            print(f"ERROR: Invalid MR URL format: {mr_url}")
            print("Expected format: https://yunxiao.devops.xiaohongshu.com/?projectId=XXX&mrId=YYY")
            sys.exit(1)

        return project_id, mr_id

    def _fetch_mr_metadata(self, project_id: str, mr_id: str) -> dict:
        """
        Fetch MR metadata from YunXiao API

        Args:
            project_id: Project ID
            mr_id: MR ID

        Returns:
            MR metadata dict
        """
        print(f"[INFO] Fetching MR metadata for #${mr_id} (project: {project_id})...")

        import urllib.request
        import ssl

        # Same SSL config as yunxiao_client.py
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

        url = f"https://yunxiao.devops.xiaohongshu.com/v3/cr/api/merge_request/metadata?projectId={project_id}&mrId={mr_id}"
        headers = {"useremail": self.user_email}

        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, context=ssl_context) as resp:
                response_data = resp.read()
                response = json.loads(response_data)

            if not response.get("success"):
                print(f"ERROR: Failed to fetch MR metadata")
                print(f"API Response: {json.dumps(response, ensure_ascii=False, indent=2)}")
                sys.exit(1)

            data = response.get("data", {})

            # Validate required fields
            required = ["sourceBranch", "sourceProjectName", "diffRefs"]
            missing = [f for f in required if not data.get(f)]
            if missing:
                print(f"ERROR: Missing required fields in MR metadata: {missing}")
                sys.exit(1)

            print(f"[SUCCESS] MR Info Retrieved")
            print(f"[INFO] Title: {data.get('title', 'N/A')}")
            print(f"[INFO] Project: {data.get('sourceProjectName')}")
            print(f"[INFO] Branch: {data.get('sourceBranch')} -> {data.get('targetBranch')}")

            return data

        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            sys.exit(1)

    def _get_repo_dir(self, project_name: str, git_host: str) -> Path:
        """
        Get or setup main repository directory

        Args:
            project_name: Project name (e.g., "group/project")
            git_host: Git host (e.g., "code.devops.xiaohongshu.com")

        Returns:
            Repository path
        """
        repo_name = Path(project_name).name
        repo_dir = self.workspace_dir / repo_name
        repo_url = f"git@{git_host}:{project_name}.git"

        if (repo_dir / ".git").exists():
            print(f"[INFO] Main repository exists: {repo_dir}")

            # Fetch latest refs
            print(f"[INFO] Fetching latest refs from origin...")
            try:
                subprocess.run(
                    ["git", "fetch", "origin"],
                    cwd=repo_dir,
                    check=True,
                    capture_output=True,
                    timeout=60
                )
                print(f"[SUCCESS] Main repository updated")
            except subprocess.CalledProcessError as e:
                print(f"[WARN] Git fetch had issues: {e.stderr.decode()}")
            except subprocess.TimeoutExpired:
                print(f"[WARN] Git fetch timed out, continuing...")

        else:
            print(f"[INFO] Cloning repository: {repo_url}")
            self.workspace_dir.mkdir(parents=True, exist_ok=True)

            try:
                subprocess.run(
                    ["git", "clone", repo_url, str(repo_dir)],
                    check=True,
                    capture_output=True,
                    timeout=300
                )
                print(f"[SUCCESS] Repository cloned successfully")
            except subprocess.CalledProcessError as e:
                print(f"ERROR: Failed to clone repository: {e.stderr.decode()}")
                sys.exit(1)
            except subprocess.TimeoutExpired:
                print(f"ERROR: Clone timed out after 300s")
                sys.exit(1)

        return repo_dir

    def _check_disk_space(self, path: Path, required_mb: int = 500) -> None:
        """
        Check available disk space

        Args:
            path: Path to check
            required_mb: Required space in MB (default: 500MB)
        """
        stat = shutil.disk_usage(path)
        available_mb = stat.free // (1024 * 1024)

        if available_mb < required_mb:
            print(f"ERROR: Insufficient disk space ({available_mb}MB available, {required_mb}MB required)")
            print(f"[INFO] Consider running: python {__file__} cleanup --stale 7")
            sys.exit(1)

        print(f"[INFO] Disk space: {available_mb}MB available")

    def _acquire_lock(self, lock_file: Path, max_attempts: int = 5) -> None:
        """
        Acquire lock file

        Args:
            lock_file: Lock file path
            max_attempts: Maximum lock attempts
        """
        for attempt in range(1, max_attempts + 1):
            try:
                lock_file.mkdir(parents=True, exist_ok=False)
                return
            except FileExistsError:
                if attempt >= max_attempts:
                    print(f"ERROR: Another process is creating this worktree")
                    print(f"[INFO] If you're sure no other process is running, remove lock: rm -rf {lock_file}")
                    sys.exit(1)
                print(f"[INFO] Waiting for lock (attempt {attempt}/{max_attempts})...")
                time.sleep(2)

    def _create_worktree(self, repo_dir: Path, worktree_dir: Path, source_branch: str) -> None:
        """
        Create git worktree

        Args:
            repo_dir: Main repository directory
            worktree_dir: Worktree directory
            source_branch: Source branch name
        """
        print(f"[INFO] Creating worktree from branch: {source_branch}")

        # Check if worktree exists
        if worktree_dir.exists():
            print(f"[INFO] Worktree directory exists: {worktree_dir}")

            # Check if registered in git
            result = subprocess.run(
                ["git", "worktree", "list"],
                cwd=repo_dir,
                capture_output=True,
                text=True
            )

            if str(worktree_dir) in result.stdout:
                print(f"[INFO] Reusing existing worktree")

                # Update worktree
                try:
                    subprocess.run(["git", "fetch", "origin"], cwd=worktree_dir, check=True, capture_output=True)
                    subprocess.run(["git", "checkout", source_branch], cwd=worktree_dir, check=True, capture_output=True)
                    subprocess.run(["git", "pull", "origin", source_branch], cwd=worktree_dir, check=True, capture_output=True)
                    print(f"[SUCCESS] Worktree updated: {worktree_dir}")
                    return
                except subprocess.CalledProcessError:
                    print(f"[WARN] Failed to update worktree, recreating...")
                    subprocess.run(["git", "worktree", "remove", str(worktree_dir), "--force"], cwd=repo_dir, capture_output=True)
                    shutil.rmtree(worktree_dir, ignore_errors=True)
            else:
                # Stale directory
                print(f"[WARN] Removing stale worktree directory")
                shutil.rmtree(worktree_dir, ignore_errors=True)
                subprocess.run(["git", "worktree", "prune"], cwd=repo_dir, capture_output=True)

        # Create new worktree
        created = False

        # Try remote branch first
        result = subprocess.run(
            ["git", "show-ref", "--verify", f"refs/remotes/origin/{source_branch}"],
            cwd=repo_dir,
            capture_output=True
        )

        if result.returncode == 0:
            print(f"[INFO] Creating worktree from remote branch: origin/{source_branch}")
            try:
                subprocess.run(
                    ["git", "worktree", "add", str(worktree_dir), f"origin/{source_branch}"],
                    cwd=repo_dir,
                    check=True,
                    capture_output=True,
                    timeout=60
                )
                created = True
                print(f"[SUCCESS] Worktree created from origin/{source_branch}")
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                pass

        # Try local branch
        if not created:
            result = subprocess.run(
                ["git", "show-ref", "--verify", f"refs/heads/{source_branch}"],
                cwd=repo_dir,
                capture_output=True
            )

            if result.returncode == 0:
                print(f"[INFO] Creating worktree from local branch: {source_branch}")
                try:
                    subprocess.run(
                        ["git", "worktree", "add", str(worktree_dir), source_branch],
                        cwd=repo_dir,
                        check=True,
                        capture_output=True,
                        timeout=60
                    )
                    created = True
                    print(f"[SUCCESS] Worktree created from local branch {source_branch}")
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                    pass

        if not created:
            print(f"ERROR: Failed to create worktree for branch: {source_branch}")
            print("[INFO] Possible reasons:")
            print("  - Branch does not exist (check MR source branch)")
            print("  - Network timeout (check connection)")
            print("  - Git operation failed (check git status)")
            sys.exit(1)

    def create(self, mr_url: str) -> None:
        """
        Create worktree for MR review

        Args:
            mr_url: YunXiao MR URL
        """
        print("[INFO] YunXiao MR Worktree Setup\n")

        # Parse URL
        project_id, mr_id = self._parse_mr_url(mr_url)

        # Fetch MR metadata
        mr_data = self._fetch_mr_metadata(project_id, mr_id)

        source_branch = mr_data["sourceBranch"]
        target_branch = mr_data.get("targetBranch", "master")
        project_name = mr_data["sourceProjectName"]
        mr_title = mr_data.get("title", f"MR #{mr_id}")
        web_url = mr_data.get("webUrl", mr_url)

        # Extract git host from webUrl
        git_host_match = re.match(r"^https?://([^/]+)/", web_url)
        if not git_host_match:
            print(f"ERROR: Failed to extract git host from: {web_url}")
            sys.exit(1)
        git_host = git_host_match.group(1)

        # Setup main repository
        repo_dir = self._get_repo_dir(project_name, git_host)

        # Check disk space
        self._check_disk_space(repo_dir)

        # Worktree paths
        worktree_name = f"mr-{mr_id}"
        worktrees_dir = repo_dir / ".worktrees"
        worktree_dir = worktrees_dir / worktree_name
        lock_file = worktrees_dir / f".lock-{worktree_name}"

        # Create .worktrees directory
        worktrees_dir.mkdir(parents=True, exist_ok=True)

        # Acquire lock
        self._acquire_lock(lock_file, max_attempts=5)

        try:
            # Create worktree
            self._create_worktree(repo_dir, worktree_dir, source_branch)

            # Save metadata
            metadata = WorktreeMetadata(
                mr_id=mr_id,
                project_id=project_id,
                source_branch=source_branch,
                target_branch=target_branch,
                mr_title=mr_title,
                mr_url=mr_url,
                created_at=datetime.now().isoformat(),
                worktree_path=str(worktree_dir)
            )

            metadata_file = worktree_dir / ".worktree.json"
            with open(metadata_file, "w") as f:
                json.dump(asdict(metadata), f, indent=2, ensure_ascii=False)

            # Create lock file in worktree
            worktree_lock = worktree_dir / ".worktree.lock"
            worktree_lock.touch()

            print(f"\n[SUCCESS] Worktree Setup Complete\n")
            print(f"Worktree:")
            print(f"  Path:   {worktree_dir}")
            print(f"  Branch: {source_branch} -> {target_branch}")
            print(f"\nMain Repository:")
            print(f"  Path: {repo_dir}")
            print(f"  Status: untouched (user's workspace preserved)")
            print(f"\nNext Steps:")
            print(f"  1. Change to worktree:  cd {worktree_dir}")
            print(f"  2. View changes:        git log origin/{target_branch}..{source_branch}")
            print(f"  3. Make fixes:          git add . && git commit && git push")
            print(f"  4. Cleanup worktree:    python {__file__} cleanup --mr {mr_id}")

        finally:
            # Release lock
            if lock_file.exists():
                shutil.rmtree(lock_file, ignore_errors=True)

    def list(self) -> None:
        """List all worktrees"""
        print("\nMR Worktrees\n" + "=" * 100)
        print(f"{'MR ID':<15} {'Branch':<30} {'Created':<20} {'Path':<35}")
        print("=" * 100)

        count = 0
        for repo_dir in self.workspace_dir.iterdir():
            if not repo_dir.is_dir():
                continue

            worktrees_dir = repo_dir / ".worktrees"
            if not worktrees_dir.exists():
                continue

            for worktree_dir in sorted(worktrees_dir.iterdir()):
                if not worktree_dir.is_dir() or worktree_dir.name.startswith("."):
                    continue

                # Read metadata
                metadata_file = worktree_dir / ".worktree.json"
                if metadata_file.exists():
                    try:
                        with open(metadata_file) as f:
                            metadata = json.load(f)

                        mr_id = metadata.get("mr_id", "unknown")
                        branch = metadata.get("source_branch", "unknown")
                        created = metadata.get("created_at", "unknown")

                        # Format created time
                        if created != "unknown":
                            try:
                                dt = datetime.fromisoformat(created)
                                days_ago = (datetime.now() - dt).days
                                created = f"{days_ago}d ago"
                            except:
                                pass

                        path = str(worktree_dir.relative_to(self.workspace_dir))

                        print(f"#{mr_id:<14} {branch:<30} {created:<20} {path:<35}")
                        count += 1
                    except:
                        pass
                else:
                    # No metadata, show basic info
                    mr_id = worktree_dir.name.replace("mr-", "")
                    path = str(worktree_dir.relative_to(self.workspace_dir))
                    print(f"#{mr_id:<14} {'(no metadata)':<30} {'unknown':<20} {path:<35}")
                    count += 1

        print("=" * 100)
        print(f"Total: {count} worktree(s)\n")

        if count > 0:
            print("[INFO] To cleanup worktrees:")
            print(f"  Specific MR:  python {__file__} cleanup --mr <id>")
            print(f"  Stale (7d+):  python {__file__} cleanup --stale 7")
            print(f"  All:          python {__file__} cleanup --all\n")

    def cleanup(self, mr_id: str = None, all_worktrees: bool = False, stale_days: int = None, force: bool = False) -> None:
        """
        Cleanup worktrees

        Args:
            mr_id: Specific MR ID to remove
            all_worktrees: Remove all worktrees
            stale_days: Remove worktrees older than N days
            force: Force removal without confirmation
        """
        if mr_id:
            self._cleanup_mr(mr_id, force)
        elif all_worktrees:
            self._cleanup_all(force)
        elif stale_days is not None:
            self._cleanup_stale(stale_days, force)
        else:
            print("ERROR: Must specify --mr, --all, or --stale")
            sys.exit(1)

    def _cleanup_mr(self, mr_id: str, force: bool) -> None:
        """Remove specific MR worktree"""
        print(f"[INFO] Cleaning up worktree for MR #{mr_id}...")

        # Find worktree
        worktree_dir = None
        repo_dir = None

        for repo in self.workspace_dir.iterdir():
            if not repo.is_dir():
                continue

            candidate = repo / ".worktrees" / f"mr-{mr_id}"
            if candidate.exists():
                worktree_dir = candidate
                repo_dir = repo
                break

        if not worktree_dir:
            print(f"[WARN] Worktree does not exist: mr-{mr_id}")
            return

        # Check for uncommitted changes
        if not force:
            try:
                result = subprocess.run(
                    ["git", "diff-index", "--quiet", "HEAD", "--"],
                    cwd=worktree_dir,
                    capture_output=True
                )
                if result.returncode != 0:
                    print(f"ERROR: Worktree has uncommitted changes: mr-{mr_id}")
                    print(f"[INFO] Options:")
                    print(f"  1. Commit changes: cd {worktree_dir} && git add . && git commit")
                    print(f"  2. Discard changes: cd {worktree_dir} && git reset --hard HEAD")
                    print(f"  3. Force remove: python {__file__} cleanup --mr {mr_id} --force")
                    return
            except:
                pass

        # Remove worktree
        try:
            subprocess.run(
                ["git", "worktree", "remove", str(worktree_dir)],
                cwd=repo_dir,
                check=True,
                capture_output=True
            )
            print(f"[SUCCESS] Removed worktree: mr-{mr_id}")
        except subprocess.CalledProcessError:
            # Try force remove
            print(f"[WARN] Normal removal failed, attempting force removal...")
            try:
                subprocess.run(
                    ["git", "worktree", "remove", str(worktree_dir), "--force"],
                    cwd=repo_dir,
                    check=True,
                    capture_output=True
                )
                print(f"[SUCCESS] Force removed worktree: mr-{mr_id}")
            except subprocess.CalledProcessError:
                # Manual cleanup
                print(f"[WARN] Git worktree remove failed, cleaning up manually...")
                shutil.rmtree(worktree_dir, ignore_errors=True)
                subprocess.run(["git", "worktree", "prune"], cwd=repo_dir, capture_output=True)
                print(f"[SUCCESS] Manually cleaned up worktree: mr-{mr_id}")

    def _cleanup_all(self, force: bool) -> None:
        """Remove all worktrees"""
        print("[INFO] Removing all MR worktrees...")

        count = 0
        failed = 0

        for repo_dir in self.workspace_dir.iterdir():
            if not repo_dir.is_dir():
                continue

            worktrees_dir = repo_dir / ".worktrees"
            if not worktrees_dir.exists():
                continue

            for worktree_dir in worktrees_dir.iterdir():
                if not worktree_dir.is_dir() or worktree_dir.name.startswith("."):
                    continue

                mr_id = worktree_dir.name.replace("mr-", "")
                print(f"[INFO] Removing worktree: mr-{mr_id}")

                try:
                    self._cleanup_mr(mr_id, force)
                    count += 1
                except:
                    failed += 1

        print(f"\n[SUCCESS] Cleanup complete: {count} removed, {failed} failed")

    def _cleanup_stale(self, days: int, force: bool) -> None:
        """Remove stale worktrees"""
        print(f"[INFO] Removing worktrees older than {days} days...")

        count = 0
        failed = 0
        skipped = 0

        cutoff_time = time.time() - (days * 86400)

        for repo_dir in self.workspace_dir.iterdir():
            if not repo_dir.is_dir():
                continue

            worktrees_dir = repo_dir / ".worktrees"
            if not worktrees_dir.exists():
                continue

            for worktree_dir in worktrees_dir.iterdir():
                if not worktree_dir.is_dir() or worktree_dir.name.startswith("."):
                    continue

                # Check age
                try:
                    mtime = worktree_dir.stat().st_mtime
                    age_days = int((time.time() - mtime) / 86400)

                    if mtime < cutoff_time:
                        mr_id = worktree_dir.name.replace("mr-", "")
                        print(f"[INFO] Removing stale worktree: mr-{mr_id} ({age_days}d old)")

                        try:
                            self._cleanup_mr(mr_id, force)
                            count += 1
                        except:
                            failed += 1
                    else:
                        skipped += 1
                except:
                    pass

        print(f"\n[SUCCESS] Cleanup complete: {count} removed, {skipped} kept (too recent), {failed} failed")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Git Worktree Management for YunXiao MR Review",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # create command
    create_parser = subparsers.add_parser("create", help="Create worktree for MR")
    create_parser.add_argument("mr_url", help="YunXiao MR URL")
    create_parser.add_argument("--workspace-dir", help="Workspace directory (default: ~/.openclaw/workspace)")

    # list command
    list_parser = subparsers.add_parser("list", help="List all worktrees")
    list_parser.add_argument("--workspace-dir", help="Workspace directory (default: ~/.openclaw/workspace)")

    # cleanup command
    cleanup_parser = subparsers.add_parser("cleanup", help="Cleanup worktrees")
    cleanup_parser.add_argument("--mr", help="Remove specific MR worktree")
    cleanup_parser.add_argument("--all", action="store_true", help="Remove all worktrees")
    cleanup_parser.add_argument("--stale", type=int, metavar="DAYS", help="Remove worktrees older than N days")
    cleanup_parser.add_argument("--force", action="store_true", help="Force removal without confirmation")
    cleanup_parser.add_argument("--workspace-dir", help="Workspace directory (default: ~/.openclaw/workspace)")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Create manager
    manager = WorktreeManager(workspace_dir=args.workspace_dir)

    # Execute command
    if args.command == "create":
        manager.create(args.mr_url)
    elif args.command == "list":
        manager.list()
    elif args.command == "cleanup":
        if not any([args.mr, args.all, args.stale]):
            cleanup_parser.print_help()
            sys.exit(1)
        manager.cleanup(mr_id=args.mr, all_worktrees=args.all, stale_days=args.stale, force=args.force)


if __name__ == "__main__":
    main()

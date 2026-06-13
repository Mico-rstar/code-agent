#!/usr/bin/env python3
"""
YunXiao CLI - Unified command-line interface for YunXiao MR operations

This CLI provides 4 subcommands for managing YunXiao merge requests:
1. create - Create a new MR
2. approve - Approve an MR with score and comment
3. update - Update MR (title, description, work items)
4. setup - Setup MR environment (clone repo, checkout branch)

All commands support the XHS_USER_EMAIL environment variable for authentication.

Usage:
    # Create MR
    python yunxiao.py create --target main --title "Fix bug"

    # Approve MR
    python yunxiao.py approve "https://yunxiao.../cr/details?projectId=xxx&mrId=yyy" --score 5

    # Update MR title
    python yunxiao.py update "https://yunxiao..." --title "New title"

    # Bind work items
    python yunxiao.py update "https://yunxiao..." --work-items "805642,805643"

    # Update title and bind work items together
    python yunxiao.py update "https://yunxiao..." --title "New title" --work-items "805642"

    # Setup MR
    python yunxiao.py setup "https://yunxiao..."

Environment:
    XHS_USER_EMAIL    User email (required for all commands)
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

# Add scripts dir to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from yunxiao_client import YunXiaoClient, YunXiaoConfig


def check_environment():
    """Verify required environment is configured"""
    # Check proxy
    if "http_proxy" not in os.environ and "HTTP_PROXY" not in os.environ:
        print("WARNING: No proxy detected. If running on XHS network, set:", file=sys.stderr)
        print("  export http_proxy=http://127.0.0.1:8888", file=sys.stderr)
        print("  export https_proxy=http://127.0.0.1:8888", file=sys.stderr)
        print()


def get_user_email() -> str:
    """
    Get user email from environment variable

    Returns:
        User email string

    Raises:
        SystemExit: If XHS_USER_EMAIL is not set
    """
    user_email = os.environ.get("XHS_USER_EMAIL")
    if not user_email:
        print("ERROR: Environment variable XHS_USER_EMAIL is not set", file=sys.stderr)
        print("Please set it: export XHS_USER_EMAIL=your@xiaohongshu.com", file=sys.stderr)
        sys.exit(1)
    return user_email


def parse_work_item_ids(work_item_ids_str: str) -> List[int]:
    """
    Parse comma-separated work item IDs

    Args:
        work_item_ids_str: Comma-separated IDs (e.g., "805642,805643")

    Returns:
        List of integer IDs

    Raises:
        ValueError: If any ID is not a valid integer
    """
    if not work_item_ids_str:
        return []

    try:
        return [int(id.strip()) for id in work_item_ids_str.split(",")]
    except ValueError as e:
        raise ValueError(f"Invalid work item ID format: {e}")


def get_git_info(repo_dir: str) -> Dict[str, str]:
    """
    Extract git information from repository

    Args:
        repo_dir: Path to git repository

    Returns:
        {
            "repo_path": "group/project",
            "source_branch": "feature/xxx",
            "remote_url": "git@code.devops.xiaohongshu.com:group/project.git"
        }

    Raises:
        RuntimeError: If not a git repo or cannot extract info
    """
    try:
        os.chdir(repo_dir)

        # Get current branch
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            check=True
        )
        source_branch = result.stdout.strip()

        if not source_branch or source_branch == "HEAD":
            raise RuntimeError("Not on a branch (detached HEAD state)")

        # Get remote URL
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            check=True
        )
        remote_url = result.stdout.strip()

        # Parse repo_path from remote URL
        # Format: git@code.devops.xiaohongshu.com:group/project.git
        # or https://code.devops.xiaohongshu.com/group/project.git
        repo_path = None

        if "@" in remote_url and ":" in remote_url:
            # SSH format
            repo_path = remote_url.split(":")[-1].replace(".git", "")
        elif remote_url.startswith("http"):
            # HTTPS format
            parts = remote_url.split("/")
            if len(parts) >= 2:
                repo_path = "/".join(parts[-2:]).replace(".git", "")

        if not repo_path or "/" not in repo_path:
            raise RuntimeError(f"Cannot parse repo_path from remote URL: {remote_url}")

        return {
            "repo_path": repo_path,
            "source_branch": source_branch,
            "remote_url": remote_url
        }

    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Git command failed: {e.stderr}")
    except Exception as e:
        raise RuntimeError(f"Failed to get git info: {e}")


def generate_title_from_commits(source_branch: str, target_branch: str) -> str:
    """
    Generate MR title from recent commits

    Args:
        source_branch: Source branch name
        target_branch: Target branch name

    Returns:
        Generated title (or source_branch if generation fails)
    """
    try:
        # Get commits that will be included in MR
        result = subprocess.run(
            ["git", "log", f"{target_branch}..{source_branch}", "--oneline", "-1"],
            capture_output=True,
            text=True,
            check=False
        )

        if result.returncode == 0 and result.stdout.strip():
            # Use first commit message as title
            first_line = result.stdout.strip().split("\n")[0]
            # Remove commit hash (first word)
            title = " ".join(first_line.split()[1:])
            return title if title else source_branch
        else:
            return source_branch

    except Exception:
        return source_branch


def generate_description_from_commits(source_branch: str, target_branch: str) -> str:
    """
    Generate MR description from recent commits

    Args:
        source_branch: Source branch name
        target_branch: Target branch name

    Returns:
        Generated description (or empty string if generation fails)
    """
    try:
        # Get all commits that will be included in MR
        result = subprocess.run(
            ["git", "log", f"{target_branch}..{source_branch}", "--oneline"],
            capture_output=True,
            text=True,
            check=False
        )

        if result.returncode == 0 and result.stdout.strip():
            commits = result.stdout.strip().split("\n")
            if len(commits) <= 1:
                return ""

            # Format as list
            desc_lines = ["## Commits"]
            for commit in commits:
                # Remove commit hash, keep message
                msg = " ".join(commit.split()[1:])
                desc_lines.append(f"- {msg}")

            return "\n".join(desc_lines)
        else:
            return ""

    except Exception:
        return ""


# ==============================================================================
# Subcommand: create
# ==============================================================================

def cmd_create(args):
    """
    Create a new MR

    This command migrates logic from create_mr.py, using YunXiaoClient.create_mr()
    """
    check_environment()
    user_email = get_user_email()

    # Extract git info
    try:
        git_info = get_git_info(args.repo_dir)
        repo_path = git_info["repo_path"]
        source_branch = args.source_branch or git_info["source_branch"]

        if not args.json:
            print(f"Repository: {repo_path}")
            print(f"Source branch: {source_branch}")
            print(f"Target branch: {args.target_branch}")

    except RuntimeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    # Create client
    client = YunXiaoClient(user_email)

    # Step 1: Search project
    if not args.json:
        print(f"\n[1/3] Searching project...")

    project_info = client.search_project(repo_path)
    if not project_info:
        print(f"ERROR: Failed to find project for repo_path: {repo_path}", file=sys.stderr)
        return 1

    if not args.json:
        print(f"✓ Found project: {project_info.name} (ID: {project_info.project_id})")

    # Generate title and description if not provided
    title = args.title
    if not title:
        title = generate_title_from_commits(source_branch, args.target_branch)
        if not args.json:
            print(f"Auto-generated title: {title}")

    description = args.description
    if not description:
        description = generate_description_from_commits(source_branch, args.target_branch)

    # Parse work item IDs
    work_item_ids = []
    if args.work_items:
        try:
            work_item_ids = parse_work_item_ids(args.work_items)
        except ValueError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1

    # Dry run mode
    if args.dry_run:
        print("\n" + "=" * 60)
        print("DRY RUN MODE - MR will NOT be created")
        print("=" * 60)
        print(f"\nProject: {project_info.name} (ID: {project_info.project_id})")
        print(f"Source: {source_branch}")
        print(f"Target: {args.target_branch}")
        print(f"Title: {title}")
        if description:
            print(f"Description:\n{description}")
        if work_item_ids:
            print(f"Work items: {', '.join(map(str, work_item_ids))}")
        print("=" * 60)
        return 0

    # Step 2: Create MR
    if not args.json:
        if work_item_ids:
            print(f"\n[2/2] Creating merge request with work items...")
        else:
            print(f"\n[2/2] Creating merge request...")

    result = client.create_mr(
        project_id=project_info.project_id,
        source_branch=source_branch,
        target_branch=args.target_branch,
        title=title,
        description=description,
        work_item_ids=work_item_ids if work_item_ids else None
    )

    if not result:
        print(f"ERROR: Failed to create MR", file=sys.stderr)
        return 1

    if not args.json:
        print(f"✓ MR created successfully!")
        print(f"  ID: {result.mr_id}")
        print(f"  IID: {result.mr_iid}")
        print(f"  URL: {result.url}")
        if work_item_ids:
            print(f"  Work items bound: {', '.join(map(str, work_item_ids))}")

    # Output result
    if args.json:
        output = {
            "status": "success",
            "mr": {
                "id": result.mr_id,
                "iid": result.mr_iid,
                "project_id": result.project_id,
                "url": result.url,
                "title": result.title,
                "source_branch": result.source_branch,
                "target_branch": result.target_branch
            }
        }
        if work_item_ids:
            output["work_items_bound"] = True
            output["work_item_ids"] = work_item_ids

        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print(f"\n{'=' * 60}")
        print(f"✅ Merge request created successfully!")
        print(f"{'=' * 60}")
        print(f"\n🔗 {result.url}\n")

    return 0


# ==============================================================================
# Subcommand: approve
# ==============================================================================

def cmd_approve(args):
    """
    Approve an MR with score and comment

    Uses YunXiaoClient.approve_mr()
    """
    check_environment()
    user_email = get_user_email()

    # Create client
    client = YunXiaoClient(user_email)

    print(f"Approving MR: {args.mr_url}")
    print(f"Score: {args.score}")
    print(f"Comment: {args.comment}")
    print()

    # Approve MR
    success = client.approve_mr(args.mr_url, args.score, args.comment)

    if success:
        print(f"\n✅ MR approved successfully!")
        return 0
    else:
        print(f"\n❌ Failed to approve MR", file=sys.stderr)
        return 1


# ==============================================================================
# Subcommand: update
# ==============================================================================

def cmd_update(args):
    """
    Update MR title, description, and/or work items

    Uses YunXiaoClient.update_mr() and bind_work_items()
    """
    check_environment()
    user_email = get_user_email()

    # Validate: at least one parameter must be provided
    if args.title is None and args.description is None and args.work_items is None:
        print("ERROR: At least one of --title, --description, or --work-items must be specified", file=sys.stderr)
        return 1

    # Create client
    client = YunXiaoClient(user_email)

    print(f"Updating MR: {args.mr_url}")
    if args.title is not None:
        print(f"New title: {args.title}")
    if args.description is not None:
        print(f"New description: {args.description}")
    if args.work_items is not None:
        print(f"Work items to bind: {args.work_items}")
    print()

    success = True

    # Update title/description if provided
    if args.title is not None or args.description is not None:
        if not client.update_mr(args.mr_url, args.title, args.description):
            success = False

    # Bind work items if provided
    if args.work_items is not None and success:
        # Parse work item IDs
        try:
            work_item_ids = parse_work_item_ids(args.work_items)
        except ValueError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1

        if not work_item_ids:
            print("ERROR: No valid work item IDs provided", file=sys.stderr)
            return 1

        # Parse MR URL
        try:
            project_id, mr_id = YunXiaoClient.parse_mr_url(args.mr_url)
        except ValueError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1

        # Bind work items
        if not client.bind_work_items(project_id, mr_id, work_item_ids):
            success = False

    if success:
        print(f"\n✅ MR updated successfully!")
        return 0
    else:
        print(f"\n❌ Failed to update MR", file=sys.stderr)
        return 1


# ==============================================================================
# Subcommand: bind-work-items
# ==============================================================================

# ==============================================================================
# Subcommand: setup
# ==============================================================================

def cmd_setup(args):
    """
    Setup MR environment (clone repo, checkout branch)

    Uses YunXiaoClient.setup_mr()
    """
    check_environment()
    user_email = get_user_email()

    # Create client
    client = YunXiaoClient(user_email)

    print(f"Setting up MR environment: {args.mr_url}")
    if args.workspace_dir:
        print(f"Workspace directory: {args.workspace_dir}")
    print()

    # Setup MR
    result = client.setup_mr(args.mr_url, args.workspace_dir)

    if not result:
        print(f"\n❌ Failed to setup MR environment", file=sys.stderr)
        return 1

    # Print result
    print(f"\n✅ MR environment setup successfully!")
    print(f"{'=' * 60}")
    print(f"Repository: {result['repo_dir']}")
    print(f"Source branch: {result['source_branch']}")
    print(f"Target branch: {result['target_branch']}")
    if result.get('original_branch'):
        print(f"Original branch: {result['original_branch']}")
    print(f"{'=' * 60}")

    return 0


# ==============================================================================
# Main entry point
# ==============================================================================

def main():
    """Main CLI entry point with argparse"""
    parser = argparse.ArgumentParser(
        description="YunXiao CLI - Unified interface for YunXiao MR operations",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create MR
  python yunxiao.py create --target main --title "Fix bug"

  # Approve MR
  python yunxiao.py approve "https://yunxiao.../cr/details?projectId=xxx&mrId=yyy" --score 5

  # Update MR
  python yunxiao.py update "https://yunxiao..." --title "New title"

  # Bind work items
  python yunxiao.py bind-work-items "https://yunxiao..." "805642,805643"

  # Setup MR
  python yunxiao.py setup "https://yunxiao..."

Environment Variables:
  XHS_USER_EMAIL    User email (required)
        """
    )

    # Create subparsers
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    subparsers.required = True

    # ==============================================================================
    # Subcommand: create
    # ==============================================================================

    parser_create = subparsers.add_parser(
        "create",
        help="Create a new MR",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Create a new YunXiao merge request",
        epilog="""
Examples:
  # Create MR with auto-generated title
  python yunxiao.py create --target main

  # Create with custom title and description
  python yunxiao.py create --target main --title "Fix login bug" --description "Fixes #123"

  # Create and bind work items
  python yunxiao.py create --target main --title "New feature" --work-items 805642,805643

  # Preview only
  python yunxiao.py create --target main --title "Test" --dry-run
        """
    )

    parser_create.add_argument(
        "--target", "--target-branch",
        dest="target_branch",
        required=True,
        help="Target branch name (e.g., main, master)"
    )
    parser_create.add_argument(
        "--source", "--source-branch",
        dest="source_branch",
        help="Source branch name (default: current branch)"
    )
    parser_create.add_argument(
        "--title",
        help="MR title (default: auto-generated from commits)"
    )
    parser_create.add_argument(
        "--description",
        help="MR description (default: auto-generated from commits)"
    )
    parser_create.add_argument(
        "--work-items",
        help="Work item IDs to bind (comma-separated, e.g., '805642,805643')"
    )
    parser_create.add_argument(
        "--repo-dir",
        default=".",
        help="Repository directory (default: current directory)"
    )
    parser_create.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview only, do not create MR"
    )
    parser_create.add_argument(
        "--json",
        action="store_true",
        help="Output result as JSON"
    )
    parser_create.set_defaults(func=cmd_create)

    # ==============================================================================
    # Subcommand: approve
    # ==============================================================================

    parser_approve = subparsers.add_parser(
        "approve",
        help="Approve an MR with score and comment",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Approve a YunXiao merge request",
        epilog="""
Examples:
  # Approve with default score (5) and comment
  python yunxiao.py approve "https://yunxiao.../cr/details?projectId=xxx&mrId=yyy"

  # Approve with custom score and comment
  python yunxiao.py approve "https://yunxiao..." --score 4 --comment "Good work"
        """
    )

    parser_approve.add_argument(
        "mr_url",
        help="MR URL (e.g., 'https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=xxx&mrId=yyy')"
    )
    parser_approve.add_argument(
        "--score",
        type=int,
        default=5,
        choices=[1, 2, 3, 4, 5],
        help="Review score (1-5, default: 5)"
    )
    parser_approve.add_argument(
        "--comment",
        default="通过",
        help="Review comment (default: '通过')"
    )
    parser_approve.set_defaults(func=cmd_approve)

    # ==============================================================================
    # Subcommand: update
    # ==============================================================================

    parser_update = subparsers.add_parser(
        "update",
        help="Update MR (title, description, work items)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Update YunXiao merge request title, description, and/or work items",
        epilog="""
Examples:
  # Update title only
  python yunxiao.py update "https://yunxiao..." --title "New title"

  # Update description only
  python yunxiao.py update "https://yunxiao..." --description "New description"

  # Update both title and description
  python yunxiao.py update "https://yunxiao..." --title "New title" --description "New description"

  # Bind work items
  python yunxiao.py update "https://yunxiao..." --work-items "805642,805643"

  # Update title and bind work items together
  python yunxiao.py update "https://yunxiao..." --title "New title" --work-items "805642"
        """
    )

    parser_update.add_argument(
        "mr_url",
        help="MR URL (e.g., 'https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=xxx&mrId=yyy')"
    )
    parser_update.add_argument(
        "--title",
        help="New MR title"
    )
    parser_update.add_argument(
        "--description",
        help="New MR description"
    )
    parser_update.add_argument(
        "--work-items",
        help="Work item IDs to bind (comma-separated, e.g., '805642,805643')"
    )
    parser_update.set_defaults(func=cmd_update)

    # ==============================================================================
    # Subcommand: setup
    # ==============================================================================

    parser_setup = subparsers.add_parser(
        "setup",
        help="Setup MR environment (clone repo, checkout branch)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Setup YunXiao merge request environment for local testing",
        epilog="""
Examples:
  # Setup with default workspace
  python yunxiao.py setup "https://yunxiao..."

  # Setup with custom workspace
  python yunxiao.py setup "https://yunxiao..." --workspace-dir /tmp/my-workspace
        """
    )

    parser_setup.add_argument(
        "mr_url",
        help="MR URL (e.g., 'https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=xxx&mrId=yyy')"
    )
    parser_setup.add_argument(
        "--workspace-dir",
        help="Workspace directory (default: ~/.openclaw/workspace)"
    )
    parser_setup.set_defaults(func=cmd_setup)

    # Parse arguments
    args = parser.parse_args()

    # Execute the selected subcommand
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

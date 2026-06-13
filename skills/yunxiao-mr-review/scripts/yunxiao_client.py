#!/usr/bin/env python3
"""
YunXiao API Client

Handles API calls to YunXiao (云效) code review platform.
Provides methods for:
- Project search (by repo path)
- MR creation (using simplified /v2/cr/api/mr/create_cr API)
- Work item binding
- MR approval (pass_cr)
- MR update (title/description)
- MR setup (clone repo, checkout branch)
"""

import json
import os
import re
import ssl
import subprocess
import urllib.request
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List, Tuple
from urllib.parse import quote


# SSL Configuration
# NOTE: XHS internal services use self-signed certificates.
# SSL verification is disabled to allow connections to internal APIs.
# This is acceptable for internal-only tools on trusted networks.
# For production deployment, configure proper certificate chain instead.
SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE


@dataclass
class YunXiaoConfig:
    """YunXiao API configuration"""
    base_url: str = "http://yunxiao.devops.xiaohongshu.com"
    codewiz_url: str = "http://codewiz.devops.xiaohongshu.com"


@dataclass
class ProjectInfo:
    """Project information from search API"""
    project_id: str
    name: str
    path_with_namespace: str


@dataclass
class MergeRequestResult:
    """Result from MR creation"""
    mr_id: str
    mr_iid: str
    project_id: str
    url: str
    source_branch: str
    target_branch: str
    title: str
    work_item_ids: List[int] = None


class YunXiaoClient:
    """YunXiao API client for MR operations"""

    def __init__(self, user_email: str, config: Optional[YunXiaoConfig] = None):
        """
        Initialize YunXiao client

        Args:
            user_email: User email (e.g., user@xiaohongshu.com)
            config: Optional YunXiaoConfig (uses defaults if not provided)
        """
        self.user_email = user_email
        self.config = config or YunXiaoConfig()
        self.impersonation_token: Optional[str] = None

        if not self.user_email:
            raise ValueError("user_email is required")

        # Initialize impersonation token for search API
        self._init_token()

    @staticmethod
    def parse_mr_url(mr_url: str) -> Tuple[str, str]:
        """
        Parse MR URL to extract project_id and mr_id

        Args:
            mr_url: MR URL (e.g., "https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=12345&mrId=678")

        Returns:
            Tuple of (project_id, mr_id)

        Raises:
            ValueError: If URL cannot be parsed

        Example:
            >>> YunXiaoClient.parse_mr_url("https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=12345&mrId=678")
            ("12345", "678")
        """
        project_id_match = re.search(r'projectId=(\d+)', mr_url)
        mr_id_match = re.search(r'mrId=(\d+)', mr_url)

        if not project_id_match or not mr_id_match:
            raise ValueError(f"Cannot extract projectId or mrId from URL: {mr_url}")

        return project_id_match.group(1), mr_id_match.group(1)

    def _init_token(self) -> bool:
        """Get impersonation token for GitLab API access"""
        url = f"{self.config.codewiz_url}/infra/api/ciuser/init_gitlab_account?email={quote(self.user_email)}"

        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, context=SSL_CONTEXT) as resp:
                response_data = resp.read()
                data = json.loads(response_data)

            if data.get("success") and "data" in data:
                self.impersonation_token = data["data"].get("impersonationToken")
                return True
            else:
                print(f"WARNING: Failed to get impersonation token: {data.get('msg', 'Unknown error')}")
                return False

        except Exception as e:
            print(f"WARNING: Failed to initialize impersonation token: {e}")
            return False

    def search_project(self, repo_path: str) -> Optional[ProjectInfo]:
        """
        Search project by repository path

        API: GET /v2/cr/api/gitlab/project/search_by_path

        Args:
            repo_path: Repository path (e.g., "group/project")

        Returns:
            ProjectInfo if found, None otherwise

        Example:
            >>> client.search_project("ee/codeview")
            ProjectInfo(project_id="37706", name="codeview", path_with_namespace="ee/codeview")
        """
        # Use new search API (same as codeview.py)
        params = {
            "type": "ALL_EXPLORE",
            "search": repo_path,
            "pageNumber": 1,
            "pageSize": 10
        }

        query_string = "&".join([f"{k}={quote(str(v))}" for k, v in params.items()])
        url = f"{self.config.base_url}/v2/cr/api/gitlab/project/search_by_path?{query_string}"

        try:
            # Manually construct request with ImpersonationToken + useremail headers
            headers = {
                "useremail": self.user_email,
                "ImpersonationToken": self.impersonation_token or "",
                "Accept": "application/json"
            }

            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, context=SSL_CONTEXT) as resp:
                response_data = resp.read()
                response = json.loads(response_data)

            # Response format: {"success": true, "data": [...]}
            success = response.get("success")
            if not success:
                error_msg = response.get("msg", "Unknown error")
                print(f"ERROR: Failed to search project: {error_msg}")
                return None

            data = response.get("data", [])
            if not isinstance(data, list):
                print(f"ERROR: Unexpected response format (data is not a list)")
                return None

            # Find exact match
            for project in data:
                if project.get("path_with_namespace") == repo_path:
                    # Handle both projectId and project_id
                    project_id = project.get("project_id") or project.get("projectId")
                    return ProjectInfo(
                        project_id=str(project_id),
                        name=project.get("name", ""),
                        path_with_namespace=project.get("path_with_namespace", "")
                    )

            # No exact match found
            print(f"ERROR: No exact match for repo_path: {repo_path}")
            print(f"Available projects:")
            for project in data:
                pid = project.get("project_id") or project.get("projectId")
                print(f"  - {project.get('path_with_namespace')} (id: {pid})")
            return None

        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return None

    def create_mr(
        self,
        project_id: str,
        source_branch: str,
        target_branch: str,
        title: str,
        description: str = "",
        work_item_ids: Optional[List[int]] = None,
    ) -> Optional[MergeRequestResult]:
        """
        Create a merge request using simplified API

        API: POST /v2/cr/api/mr/create_cr

        IMPORTANT: This API only supports basic MR creation. Advanced features are NOT supported:
        - reviewers: Cannot assign reviewers during creation
        - squash: Cannot set squash merge option
        - removeSourceBranch: Cannot configure branch deletion
        - enableAiCodeReview: Cannot enable AI review

        Use update_mr.sh or bind_work_items() for post-creation operations.

        Args:
            project_id: Project ID (from search_project)
            source_branch: Source branch name
            target_branch: Target branch name
            title: MR title
            description: MR description (optional)
            work_item_ids: PingCode work item IDs to bind (optional)

        Returns:
            MergeRequestResult if successful, None otherwise
        """
        url = f"{self.config.base_url}/v2/cr/api/mr/create_cr"

        payload = {
            "projectId": project_id,
            "sourceBranch": source_branch,
            "targetBranch": target_branch,
            "title": title,
            "description": description
        }

        # Add work item IDs if provided
        if work_item_ids:
            payload["workItemIds"] = work_item_ids

        try:
            response = self._post(url, payload)

            # Check success
            success = response.get("success")
            if not success:
                code = response.get("code", "unknown")
                msg = response.get("msg", response.get("message", "Unknown error"))
                print(f"ERROR: Failed to create MR (code={code}): {msg}")

                # Show data if available
                if "data" in response:
                    print(f"Response data: {json.dumps(response['data'], ensure_ascii=False, indent=2)}")
                return None

            # Extract result
            data = response.get("data", {})
            # Note: New API returns "mrIid" not "iid", and no "id" field
            mr_iid = str(data.get("mrIid", data.get("iid", "")))
            mr_id = str(data.get("id", mr_iid))  # Use mrIid as fallback for id

            if not mr_iid:
                print(f"ERROR: Missing mrIid in response")
                print(f"Response: {json.dumps(response, ensure_ascii=False, indent=2)}")
                return None

            # Build MR URL
            fe_url = "https://yunxiao.devops.xiaohongshu.com"
            mr_url = f"{fe_url}/cr/details?mrId={mr_iid}&projectId={project_id}"

            return MergeRequestResult(
                mr_id=mr_id,
                mr_iid=mr_iid,
                project_id=project_id,
                url=mr_url,
                source_branch=source_branch,
                target_branch=target_branch,
                title=data.get("title", title),
                work_item_ids=data.get("workItemIds", [])
            )

        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return None

    def bind_work_items(
        self,
        project_id: str,
        mr_id: str,
        work_item_ids: List[int]
    ) -> bool:
        """
        Bind work items to a merge request

        API: POST /v2/cr/api/mr/bind_work_items

        Args:
            project_id: Project ID
            mr_id: MR ID (iid, not the internal id)
            work_item_ids: List of work item IDs to bind

        Returns:
            True if successful, False otherwise

        Example:
            >>> client.bind_work_items("37706", "123", [805642, 805643])
            True
        """
        url = f"{self.config.base_url}/v2/cr/api/mr/bind_work_items"

        payload = {
            "projectId": project_id,
            "mrId": mr_id,
            "workItemIds": work_item_ids
        }

        try:
            response = self._post(url, payload)

            # Check success
            success = response.get("success")
            if not success:
                code = response.get("code", "unknown")
                msg = response.get("msg", response.get("message", "Unknown error"))
                print(f"ERROR: Failed to bind work items (code={code}): {msg}")

                # Show data if available
                if "data" in response:
                    print(f"Response data: {json.dumps(response['data'], ensure_ascii=False, indent=2)}")
                return False

            return True

        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return False

    def get_mr_metadata(self, project_id: str, mr_id: str) -> Optional[Dict[str, Any]]:
        """
        Get MR metadata for approve/update/setup operations

        API: GET /v3/cr/api/merge_request/metadata

        Args:
            project_id: Project ID
            mr_id: MR ID (iid)

        Returns:
            MR metadata dict if successful, None otherwise

        Example:
            >>> client.get_mr_metadata("37706", "123")
            {"sourceBranch": "feature/...", "targetBranch": "main", ...}
        """
        url = f"{self.config.base_url}/v3/cr/api/merge_request/metadata?projectId={project_id}&mrId={mr_id}"

        try:
            response = self._get(url)

            if not response.get("success"):
                error_msg = response.get("msg", response.get("message", "Unknown error"))
                print(f"ERROR: Failed to get MR metadata: {error_msg}")
                return None

            return response.get("data")

        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return None

    def can_approve_mr(self, project_id: str, mr_id: str) -> bool:
        """
        Check if current user can approve the MR

        API: GET /v2/cr/api/reviewer/approve_status

        Args:
            project_id: Project ID
            mr_id: MR ID (iid)

        Returns:
            True if user can approve, False otherwise

        Example:
            >>> client.can_approve_mr("37706", "83")
            True
        """
        url = f"{self.config.base_url}/v2/cr/api/reviewer/approve_status?projectId={project_id}&mrIid={mr_id}"

        try:
            response = self._get(url)

            if not response.get("success"):
                error_msg = response.get("msg", response.get("message", "Unknown error"))
                print(f"ERROR: Failed to check approve status: {error_msg}")
                return False

            data = response.get("data", {})
            can_approve = data.get("can_approve", False)

            return can_approve

        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return False

    def get_reviewer_list(self, project_id: str, mr_id: str) -> List[Dict[str, Any]]:
        """
        Get current user's reviewer list for approval

        API: GET /v2/cr/api/reviewer/acquire_contained_reviewer_list

        Args:
            project_id: Project ID
            mr_id: MR ID (iid)

        Returns:
            List of reviewers (empty if user is not a reviewer)

        Example:
            >>> client.get_reviewer_list("37706", "123")
            [{"groupFlag": 0, "reviewerEmail": "user@xiaohongshu.com", "reviewerGroupId": 0}]
        """
        url = f"{self.config.base_url}/v2/cr/api/reviewer/acquire_contained_reviewer_list?projectId={project_id}&mrIid={mr_id}"

        try:
            response = self._get(url)

            if not response.get("success"):
                error_msg = response.get("msg", response.get("message", "Unknown error"))
                print(f"ERROR: Failed to get reviewer list: {error_msg}")
                return []

            data = response.get("data", [])
            if not isinstance(data, list):
                print(f"WARNING: Unexpected response format (data is not a list)")
                return []

            # Build reviewer list in the format expected by pass_cr API
            reviewer_list = []
            for entry in data:
                # Safely extract reviewer email (handle None case)
                reviewer_user = entry.get("reviewerUser") or {}
                reviewer_email = reviewer_user.get("email", entry.get("reviewerEmail", entry.get("email", "")))

                # Safely extract reviewer group ID (handle None case)
                reviewer_group = entry.get("reviewerGroup") or {}
                reviewer_group_id = reviewer_group.get("id", entry.get("reviewerGroupId", 0))

                reviewer_list.append({
                    "groupFlag": entry.get("groupFlag", 0),
                    "reviewerEmail": reviewer_email,
                    "reviewerGroupId": reviewer_group_id
                })

            return reviewer_list

        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return []

    def approve_mr(
        self,
        mr_url: str,
        score: int = 5,
        comment: str = "通过"
    ) -> bool:
        """
        Approve MR (migrated from approve_mr.sh logic)

        API: POST /v2/cr/api/operate/pass_cr

        Args:
            mr_url: MR URL (e.g., "https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=12345&mrId=678")
            score: Review score (1-5, default: 5)
            comment: Review comment (default: "通过")

        Returns:
            True on success, False otherwise

        Example:
            >>> client.approve_mr("https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=12345&mrId=678")
            True
        """
        # Parse URL
        try:
            project_id, mr_id = self.parse_mr_url(mr_url)
        except ValueError as e:
            print(f"ERROR: {e}")
            return False

        # Validate score
        if not 1 <= score <= 5:
            print(f"ERROR: Score must be between 1 and 5, got: {score}")
            return False

        # Get impersonation token (already initialized in __init__)
        if not self.impersonation_token:
            print(f"WARNING: No impersonation token available")

        # Get MR metadata
        metadata = self.get_mr_metadata(project_id, mr_id)
        if not metadata:
            return False

        # Check MR status
        mr_status = metadata.get("status", metadata.get("state", "unknown"))
        if mr_status == "merged":
            print(f"ERROR: MR is already merged, cannot approve")
            return False
        if mr_status in ["closed", "close"]:
            print(f"ERROR: MR is closed, cannot approve")
            return False

        # Check if user can approve using the simplified API
        can_approve = self.can_approve_mr(project_id, mr_id)
        if not can_approve:
            print(f"ERROR: Current user ({self.user_email}) cannot approve this MR")
            print(f"  Possible reasons: not a reviewer, already approved, or MR settings don't allow")
            return False

        print(f"INFO: User has permission to approve this MR")

        # Get reviewer list (required by backend for proper approval processing)
        reviewer_list = self.get_reviewer_list(project_id, mr_id)
        if not reviewer_list:
            print(f"WARNING: Failed to get reviewer list")
            # Try with empty list as fallback
            reviewer_list = []

        # Approve the MR
        url = f"{self.config.base_url}/v2/cr/api/operate/pass_cr"
        payload = {
            "projectId": project_id,
            "mrIid": mr_id,
            "score": score,
            "comment": comment,
            "reviewerList": reviewer_list
        }

        try:
            response = self._post(url, payload)

            if not response.get("success"):
                code = response.get("code", "unknown")
                msg = response.get("msg", response.get("message", "Unknown error"))
                print(f"ERROR: Failed to approve MR (code={code}): {msg}")
                return False

            print(f"SUCCESS: MR approved successfully!")

            # Show warnings if there are still pending reviewers or paths
            data = response.get("data", {})
            no_pass_reviewers = data.get("noPassBlockReviewer", [])
            no_pass_paths = data.get("noPassPathList", [])

            if no_pass_reviewers:
                print(f"WARNING: Still waiting for block reviewers: {no_pass_reviewers}")
            if no_pass_paths:
                print(f"WARNING: Paths not yet approved: {no_pass_paths}")

            return True

        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return False

    def update_mr(
        self,
        mr_url: str,
        title: Optional[str] = None,
        description: Optional[str] = None
    ) -> bool:
        """
        Update MR title and/or description (migrated from update_mr.sh logic)

        API: POST /v2/cr/api/operate/update_content

        Args:
            mr_url: MR URL (e.g., "https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=12345&mrId=678")
            title: New MR title (optional)
            description: New MR description (optional)

        Returns:
            True on success, False otherwise

        Example:
            >>> client.update_mr("https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=12345&mrId=678", title="New title")
            True
        """
        # Parse URL
        try:
            project_id, mr_id = self.parse_mr_url(mr_url)
        except ValueError as e:
            print(f"ERROR: {e}")
            return False

        # At least one of title or description must be provided
        if title is None and description is None:
            print(f"ERROR: At least one of title or description must be specified")
            return False

        # Get impersonation token (already initialized in __init__)
        if not self.impersonation_token:
            print(f"WARNING: No impersonation token available")

        # Get MR metadata
        metadata = self.get_mr_metadata(project_id, mr_id)
        if not metadata:
            return False

        # Check MR status
        mr_status = metadata.get("status", metadata.get("state", "unknown"))
        if mr_status == "merged":
            print(f"ERROR: MR is already merged, cannot update")
            return False
        if mr_status in ["closed", "close"]:
            print(f"ERROR: MR is closed, cannot update")
            return False

        # Use current values for fields not being updated
        final_title = title if title is not None else metadata.get("title", "")
        final_description = description if description is not None else metadata.get("description", "")

        if title is not None:
            print(f"INFO: Updating title: '{metadata.get('title')}' -> '{title}'")
        if description is not None:
            print(f"INFO: Updating description")

        # Update the MR
        url = f"{self.config.base_url}/v2/cr/api/operate/update_content"
        payload = {
            "mrIid": mr_id,
            "projectId": project_id,
            "title": final_title,
            "description": final_description,
            "testPlan": ""
        }

        try:
            response = self._post(url, payload)

            if not response.get("success"):
                code = response.get("code", "unknown")
                msg = response.get("msg", response.get("message", "Unknown error"))
                print(f"ERROR: Failed to update MR (code={code}): {msg}")
                return False

            print(f"SUCCESS: MR content updated successfully!")
            return True

        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return False

    def setup_mr(
        self,
        mr_url: str,
        workspace_dir: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Setup MR environment (migrated from setup_mr.sh logic)

        This method:
        1. Gets MR metadata
        2. Clones or updates the repository
        3. Checks out the source branch
        4. Auto-stashes uncommitted changes if any

        Args:
            mr_url: MR URL (e.g., "https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=12345&mrId=678")
            workspace_dir: Workspace directory (default: /tmp/yunxiao-mrs/)

        Returns:
            Dict with keys: repo_dir, source_branch, target_branch, original_branch
            Empty dict on failure

        Example:
            >>> result = client.setup_mr("https://yunxiao.devops.xiaohongshu.com/cr/details?projectId=12345&mrId=678")
            >>> print(result["repo_dir"])
            /tmp/yunxiao-mrs/codeview
        """
        # Parse URL
        try:
            project_id, mr_id = self.parse_mr_url(mr_url)
        except ValueError as e:
            print(f"ERROR: {e}")
            return {}

        # Get MR metadata
        metadata = self.get_mr_metadata(project_id, mr_id)
        if not metadata:
            return {}

        source_branch = metadata.get("sourceBranch", "")
        target_branch = metadata.get("targetBranch", "")
        web_url = metadata.get("webUrl", "")
        project_name = metadata.get("sourceProjectName", "")

        if not all([source_branch, target_branch, web_url, project_name]):
            print(f"ERROR: Missing required fields in MR metadata")
            return {}

        print(f"INFO: Title: {metadata.get('title')}")
        print(f"INFO: Project: {project_name}")
        print(f"INFO: Branch: {source_branch} -> {target_branch}")

        # Extract git host from webUrl
        git_host_match = re.search(r'^https?://([^/]+)/', web_url)
        if not git_host_match:
            print(f"ERROR: Failed to extract git host from: {web_url}")
            return {}

        git_host = git_host_match.group(1)

        # Construct Git SSH URL
        repo_url = f"git@{git_host}:{project_name}.git"
        repo_name = os.path.basename(project_name)

        # Determine workspace directory
        if workspace_dir is None:
            workspace_dir = os.environ.get("OPENCLAW_WORKSPACE", os.path.expanduser("~/.openclaw/workspace"))

        repo_dir = os.path.join(workspace_dir, repo_name)

        original_branch = ""

        # Clone or update repo
        if os.path.isdir(os.path.join(repo_dir, ".git")):
            print(f"INFO: Repo exists: {repo_dir}")

            # Change to repo directory
            os.chdir(repo_dir)

            # Check for uncommitted changes and auto-stash
            try:
                subprocess.run(
                    ["git", "diff-index", "--quiet", "HEAD", "--"],
                    check=True,
                    capture_output=True
                )
            except subprocess.CalledProcessError:
                print(f"WARNING: Repository has uncommitted changes, auto-stashing...")
                _date_str = os.popen('date +"%Y-%m-%d %H:%M:%S"').read().strip()
                stash_msg = f"auto-stash by setup_mr at {_date_str}"
                subprocess.run(["git", "stash", "push", "-m", stash_msg], check=True)
                print(f"SUCCESS: Changes stashed. To restore later: git stash pop")

            # Check for untracked files
            result = subprocess.run(
                ["git", "ls-files", "--others", "--exclude-standard"],
                capture_output=True,
                text=True
            )
            untracked_files = result.stdout.strip().split("\n") if result.stdout.strip() else []
            if untracked_files:
                print(f"INFO: Repository has {len(untracked_files)} untracked file(s) (will not be affected)")

            # Fetch latest
            subprocess.run(["git", "fetch", "origin"], check=True)

        else:
            print(f"INFO: Cloning repo: {repo_url}")
            os.makedirs(os.path.dirname(repo_dir), exist_ok=True)
            subprocess.run(["git", "clone", repo_url, repo_dir], check=True)
            os.chdir(repo_dir)

        # Record current branch
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            check=True
        )
        current_branch = result.stdout.strip()

        # Checkout source branch
        if current_branch != source_branch:
            print(f"INFO: Switching from '{current_branch}' to '{source_branch}'")
            original_branch = current_branch

            # Try to checkout existing branch
            result = subprocess.run(
                ["git", "checkout", source_branch],
                capture_output=True,
                text=True
            )

            if result.returncode != 0:
                # Try to create from remote if doesn't exist locally
                result = subprocess.run(
                    ["git", "checkout", "-b", source_branch, f"origin/{source_branch}"],
                    capture_output=True,
                    text=True
                )

                if result.returncode != 0:
                    print(f"ERROR: Failed to checkout branch '{source_branch}'")
                    return {}
        else:
            print(f"INFO: Already on branch '{source_branch}'")

        # Pull latest changes
        subprocess.run(
            ["git", "pull", "origin", source_branch],
            capture_output=True,
            stderr=subprocess.DEVNULL
        )

        print(f"SUCCESS: Ready: {repo_dir} (branch: {source_branch})")

        return {
            "repo_dir": repo_dir,
            "source_branch": source_branch,
            "target_branch": target_branch,
            "original_branch": original_branch
        }

    def _get(self, url: str) -> Dict[str, Any]:
        """
        Generic GET request

        Args:
            url: Full API endpoint URL

        Returns:
            Parsed JSON response

        Raises:
            Exception: On HTTP error or network failure
        """
        headers = {
            "useremail": self.user_email
        }

        req = urllib.request.Request(url, headers=headers)

        with urllib.request.urlopen(req, context=SSL_CONTEXT) as resp:
            response_data = resp.read()
            return json.loads(response_data)

    def _post(self, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generic POST request with JSON payload

        Args:
            url: Full API endpoint URL
            payload: JSON payload

        Returns:
            Parsed JSON response

        Raises:
            Exception: On HTTP error or network failure
        """
        body = json.dumps(payload).encode('utf-8')
        headers = {
            "Content-Type": "application/json",
            "useremail": self.user_email,
            "User-Agent": "Python-urllib/3.x"
        }

        # Add impersonation token if available
        if self.impersonation_token:
            headers["impersonationtoken"] = self.impersonation_token

        req = urllib.request.Request(url, data=body, headers=headers)

        with urllib.request.urlopen(req, context=SSL_CONTEXT) as resp:
            response_data = resp.read()
            return json.loads(response_data)

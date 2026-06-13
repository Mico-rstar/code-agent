#!/usr/bin/env python3
"""
PingCode API Client

Handles API calls to PingCode MCP endpoints and field type conversion.
"""

import json
import re
import ssl
import urllib.request
from typing import Dict, Any, Optional
from urllib.parse import urlparse


# SSL Configuration
# NOTE: XHS internal services use self-signed certificates.
# SSL verification is disabled to allow connections to internal APIs.
# This is acceptable for internal-only tools on trusted networks.
# For production deployment, configure proper certificate chain instead.
SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE

BASE_URL = "https://pingcode2.devops.xiaohongshu.com"


def parse_pingcode_url(url: str) -> Dict[str, Optional[str]]:
    """
    Parse PingCode URL and extract workspace_id and business_line_id

    Supports:
    - /my-space/{workspace_id}/{business_line_id?}/...
    - /work-item-detail/{work_item_id} (future use)

    Args:
        url: PingCode URL

    Returns:
        {
            "workspace_id": str or None,
            "business_line_id": str or None,
            "url_type": "my-space" | "work-item-detail" | "unknown"
        }

    Examples:
        >>> parse_pingcode_url("https://pingcode2.devops.xiaohongshu.com/my-space/60/0000005320/tasks?viewId=3")
        {
            "workspace_id": "60",
            "business_line_id": "0000005320",
            "url_type": "my-space"
        }

        >>> parse_pingcode_url("https://pingcode2.devops.xiaohongshu.com/my-space/85/tasks")
        {
            "workspace_id": "85",
            "business_line_id": None,
            "url_type": "my-space"
        }
    """
    parsed = urlparse(url)

    # Check domain
    if 'pingcode2.devops.xiaohongshu.com' not in parsed.netloc:
        return {"workspace_id": None, "business_line_id": None, "url_type": "unknown"}

    path = parsed.path

    # Pattern 1: /my-space/{workspace_id}/{business_line_id?}/...
    match = re.match(r'/my-space/(\d+)(?:/(\d+))?', path)
    if match:
        return {
            "workspace_id": match.group(1),
            "business_line_id": match.group(2),  # May be None
            "url_type": "my-space"
        }

    # Pattern 2: /work-item-detail/{work_item_id}
    match = re.match(r'/work-item-detail/(\d+)', path)
    if match:
        return {
            "workspace_id": None,
            "business_line_id": None,
            "url_type": "work-item-detail"
        }

    return {"workspace_id": None, "business_line_id": None, "url_type": "unknown"}


class PingCodeClient:
    """PingCode API client for MCP operations"""

    def __init__(self, user_email: str):
        """
        Initialize PingCode client

        Args:
            user_email: User email (e.g., liukai3@xiaohongshu.com)
        """
        self.user_email = user_email
        if not self.user_email:
            raise ValueError("user_email is required")

    def get_form(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        """
        Get bug creation form structure

        API: /redpingcode/openapi/mcp/work_item/recommend_create_form

        Args:
            workspace_id: Workspace ID (e.g., "60")

        Returns:
            Form structure with fields and options, or None on error
        """
        url = f"{BASE_URL}/redpingcode/openapi/mcp/work_item/recommend_create_form"
        payload = {
            "userEmail": self.user_email,
            "workSpaceId": workspace_id,
            "subTypeCode": "BUG_SUBTYPE_DEFAULT"
        }

        try:
            response = self._post(url, payload)
            if response.get("success"):
                data = response.get("data", {})
                return data
            else:
                error_msg = response.get("msg", "Unknown error")
                print(f"ERROR: Failed to get form: {error_msg}")
                return None
        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return None

    def create_bug(self, workspace_id: str, subtype_id: str, form_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Create a bug work item

        API: /redpingcode/openapi/mcp/work_item/create/local

        Args:
            workspace_id: Workspace ID
            subtype_id: Subtype ID (from form metadata)
            form_data: Formatted form data with field values

        Returns:
            Created work item info (id, url), or None on error
        """
        url = f"{BASE_URL}/redpingcode/openapi/mcp/work_item/create/local"
        payload = {
            "userEmail": self.user_email,
            "workSpaceId": workspace_id,
            "subTypeId": subtype_id,
            "workItemTypeKey": "bug",
            "formData": form_data
        }

        try:
            # Debug: print request
            import os as debug_os
            if debug_os.environ.get("DEBUG_PINGCODE"):
                import json
                print(f"\nDEBUG: Create request payload:")
                print(json.dumps(payload, ensure_ascii=False, indent=2))

            response = self._post(url, payload)

            # Debug: print response
            if debug_os.environ.get("DEBUG_PINGCODE"):
                import json
                print(f"\nDEBUG: Create response:")
                print(json.dumps(response, ensure_ascii=False, indent=2))

            if response.get("success"):
                data = response.get("data", {})
                work_item_id = data.get("id")
                work_item_url = f"{BASE_URL}/work-item-detail/{work_item_id}"

                # Extract workspace name and readableMap
                readable_map = data.get("readableMap", {})
                workspace_name = readable_map.get("所属空间")

                result = {
                    "id": work_item_id,
                    "url": work_item_url,
                    "readableMap": readable_map
                }
                if workspace_name:
                    result["workSpaceName"] = workspace_name

                return result
            else:
                error_msg = response.get("msg", "Unknown error")
                print(f"ERROR: Failed to create bug: {error_msg}")
                return None
        except Exception as e:
            print(f"ERROR: API request failed: {e}")
            return None

    def format_field_value(
        self,
        field_type: str,
        value: Any
    ) -> Any:
        """
        Format field value according to PingCode field type

        Supported types (11 total):
        - SELECT: String (option key)
        - MULTI_SELECT: List[String] (option keys)
        - USER: String (email)
        - MULTI_USER: List[String] (emails)
        - ROLE_MULTI_USER: List[String] (emails)
        - TREE_SELECT: String (option key)
        - STRING/TEXT/TEXTAREA: String
        - INT/FLOAT: Number
        - DATE: String → epoch millis
        - COMPOUND: List[String]

        Args:
            field_type: Field type (e.g., "SELECT", "MULTI_SELECT")
            value: Raw value to format

        Returns:
            Formatted value ready for API submission
        """
        if value is None:
            return None

        # Single-select types → String (extract key if dict)
        if field_type in ["SELECT", "TREE_SELECT"]:
            if isinstance(value, dict):
                return str(value.get("key", value))
            return str(value)

        # Multi-select types → List[String] (extract keys if dict)
        if field_type in ["MULTI_SELECT", "COMPOUND"]:
            if isinstance(value, list):
                result = []
                for v in value:
                    if isinstance(v, dict):
                        result.append(str(v.get("key", v)))
                    else:
                        result.append(str(v))
                return result
            else:
                if isinstance(value, dict):
                    return [str(value.get("key", value))]
                return [str(value)]

        # User types
        if field_type == "USER":
            return str(value)

        if field_type in ["MULTI_USER", "ROLE_MULTI_USER"]:
            if isinstance(value, list):
                return [str(v) for v in value]
            else:
                return [str(value)]

        # Text types → String
        if field_type in ["STRING", "TEXT", "TEXTAREA"]:
            return str(value)

        # Number types → Number
        if field_type == "INT":
            try:
                return int(value)
            except (ValueError, TypeError):
                return None

        if field_type == "FLOAT":
            try:
                return float(value)
            except (ValueError, TypeError):
                return None

        # Date type → epoch millis
        if field_type == "DATE":
            # Expected input: ISO string or epoch millis
            # For simplicity, if it's already a number, use it
            if isinstance(value, (int, float)):
                return int(value)
            # Otherwise, parse ISO string
            try:
                from datetime import datetime
                dt = datetime.fromisoformat(str(value))
                return int(dt.timestamp() * 1000)
            except Exception:
                return None

        # Unknown type → pass through
        return value

    def _post(self, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generic POST request with JSON payload

        Args:
            url: API endpoint URL
            payload: JSON payload

        Returns:
            Parsed JSON response

        Raises:
            Exception: On HTTP error or network failure
        """
        body = json.dumps(payload).encode('utf-8')
        headers = {
            'Content-Type': 'application/json'
        }
        req = urllib.request.Request(url, data=body, headers=headers)

        with urllib.request.urlopen(req, context=SSL_CONTEXT) as resp:
            response_data = resp.read()
            return json.loads(response_data)

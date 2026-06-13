#!/usr/bin/env python3
"""
PingCode Bug Creator - AI-Native Design

Core Principles:
- Script handles API communication only
- Claude (AI) handles field inference by reading configuration
- Configuration designed for AI understanding (includes human-readable labels)

Usage:
    # Initialize workspace (first time)
    python create_bug.py --init --workspace-id 60

    # Create bug with JSON data (recommended)
    python create_bug.py --workspace-id 60 --data '{"name":"Bug标题",...}'

    # Preview before creating
    python create_bug.py --workspace-id 60 --data '...' --dry-run

Environment:
    XHS_USER_EMAIL      User email (required, usually pre-set)
"""

import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

# Add scripts dir to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pingcode_client import PingCodeClient, parse_pingcode_url


CONFIG_PATH = Path.home() / ".pingcode-config.json"


def load_config() -> Optional[Dict[str, Any]]:
    """Load configuration from ~/.pingcode-config.json"""
    if not CONFIG_PATH.exists():
        return None

    try:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"ERROR: Failed to load config: {e}")
        return None


def save_config(config: Dict[str, Any]) -> None:
    """Save configuration to ~/.pingcode-config.json"""
    try:
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"ERROR: Failed to save config: {e}")


def extract_form_meta(form_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract form metadata from API response

    Saves only required fields with:
    - Field type and Chinese name (fieldName)
    - First 5 sample options for SELECT types
    - Total options count

    Args:
        form_data: Raw form data from API

    Returns:
        Compact metadata for AI inference
    """
    field_list = form_data.get("formFieldList", [])

    fields = {}
    for field in field_list:
        field_key = field.get("fieldKey")
        field_type = str(field.get("fieldType", "STRING"))
        is_required = field.get("isRequired", 0) == 1

        # Only save required fields (keeps config compact)
        if not is_required:
            continue

        field_info = {
            "type": field_type,
            "fieldName": field.get("fieldName")  # Chinese name for dynamic mapping
        }

        # Save first 5 sample options for SELECT types (enough for AI inference)
        option_values = field.get("optionValues", [])
        if option_values and field_type in ["SELECT", "MULTI_SELECT", "TREE_SELECT"]:
            sample_options = []
            for opt in option_values[:5]:
                sample_options.append({
                    "id": opt.get("key"),
                    "label": opt.get("value")
                })
            field_info["sampleOptions"] = sample_options
            field_info["totalOptions"] = len(option_values)

        fields[field_key] = field_info

    return {
        "lastUpdated": datetime.now().isoformat(),
        "fields": fields
    }


def convert_user_data_to_api_format(
    user_data: Dict[str, Any],
    form_data: Dict[str, Any],
    client: Any
) -> Dict[str, Any]:
    """
    Convert user-friendly data to API format with proper field type conversion

    Args:
        user_data: User-provided data (may use labels instead of IDs)
        form_data: Form metadata from get_form API
        client: PingCodeClient instance for field conversion

    Returns:
        API-ready data with converted field values

    Example:
        user_data = {"bugType": "功能", "priority": "P2"}
        → {"bugType": ["0000010000"], "priority": "000003"}
    """
    converted = {}
    form_fields = {field.get("fieldKey"): field for field in form_data.get("formFieldList", [])}

    for field_key, user_value in user_data.items():
        field_info = form_fields.get(field_key)
        if not field_info:
            # Field not in form metadata, pass through
            converted[field_key] = user_value
            continue

        field_type = field_info.get("fieldType")
        option_values = field_info.get("optionValues", [])

        # For SELECT/MULTI_SELECT/TREE_SELECT fields with labels
        if option_values and field_type in ["SELECT", "MULTI_SELECT", "TREE_SELECT"]:
            # Try to find ID by label
            matched_id = None
            for option in option_values:
                if option.get("value") == user_value or option.get("key") == user_value:
                    matched_id = option.get("key")
                    break

            if matched_id:
                # Convert to proper format using client's format_field_value
                converted[field_key] = client.format_field_value(field_type, matched_id)
            else:
                # Assume user provided ID directly
                converted[field_key] = client.format_field_value(field_type, user_value)
        else:
            # Use client's format_field_value for type conversion
            converted[field_key] = client.format_field_value(field_type, user_value)

    return converted


def init_config(workspace_id: str, user_email: str) -> Dict[str, Any]:
    """
    Initialize configuration for a workspace

    Args:
        workspace_id: Workspace ID (e.g., "60")
        user_email: User email

    Returns:
        Initialized config dict
    """
    print(f"Initializing PingCode configuration...")
    print(f"  Workspace ID: {workspace_id}")
    print(f"  User Email: {user_email}")

    # Load existing config or create new one
    config = load_config()
    if not config:
        config = {
            "version": "2.0",
            "workspaces": {},
            "userEmail": user_email
        }
    else:
        config["userEmail"] = user_email

    # Fetch form metadata from API
    print(f"  Fetching form metadata...")
    client = PingCodeClient(user_email)
    form_data = client.get_form(workspace_id)

    workspace_name = "未知"
    form_meta = None

    if form_data:
        # Extract workspace name from formFieldList
        for field in form_data.get('formFieldList', []):
            if field.get('fieldKey') == 'workSpaceId':
                default_value = field.get('defaultValue', {})
                if isinstance(default_value, dict):
                    workspace_name = default_value.get('value', '未知')
                break

        # Extract simplified form metadata
        form_meta = extract_form_meta(form_data)
        # formMeta 只包含必填字段
        print(f"  ✓ Found {len(form_meta['fields'])} required fields")
        print(f"  ✓ Workspace name: {workspace_name}")

    # Initialize workspace config
    config["workspaces"][workspace_id] = {
        "name": workspace_name,
        "formMeta": form_meta,
        "lastCreated": None
    }

    save_config(config)
    print(f"✓ Configuration initialized for workspace {workspace_id}")
    print(f"✓ Config saved to {CONFIG_PATH}")
    return config


def update_last_created(
    config: Dict[str, Any],
    workspace_id: str,
    form_data: Dict[str, Any],
    readable_map: Dict[str, str]
) -> None:
    """
    Update lastCreated for template learning

    Saves field values as {id, label} so AI can understand and reuse them.

    Args:
        config: Configuration dict
        workspace_id: Workspace ID
        form_data: Submitted form data (IDs)
        readable_map: Human-readable labels from API
    """
    workspace_config = config["workspaces"].get(workspace_id, {})

    # Build lastCreated from form_data and readable_map
    last_created = {
        "timestamp": datetime.now().isoformat()
    }

    # Get formMeta for dynamic field name mapping
    form_meta = workspace_config.get("formMeta", {})
    fields_info = form_meta.get("fields", {})

    # Save all fields with labels for AI understanding
    for field_key, value in form_data.items():
        if field_key in ["workSpaceId", "subTypeId"]:
            continue

        # String fields: save value directly
        if field_key in ["name", "description", "owner"]:
            last_created[field_key] = value
        # Select fields: save {id, label} structure
        else:
            field_name = fields_info.get(field_key, {}).get("fieldName", "")
            label = readable_map.get(field_name, "") if field_name else ""

            last_created[field_key] = {
                "id": value,
                "label": label
            }

    workspace_config["lastCreated"] = last_created
    save_config(config)


def display_form_data(
    form_data: Dict[str, Any],
    workspace_name: str
) -> None:
    """Display form data before submission"""
    print("\n" + "=" * 60)
    print("PingCode Bug 工作项 - 待提交数据")
    print("=" * 60)
    print(f"\n所属空间: {workspace_name}")
    print(f"\n提交数据:")
    print(json.dumps(form_data, ensure_ascii=False, indent=2))
    print("=" * 60)


def check_environment():
    """Verify required environment is configured"""
    # Check proxy
    if "http_proxy" not in os.environ and "HTTP_PROXY" not in os.environ:
        print("WARNING: No proxy detected. If running on XHS network, set:", file=sys.stderr)
        print("  export http_proxy=http://127.0.0.1:8888", file=sys.stderr)
        print("  export https_proxy=http://127.0.0.1:8888", file=sys.stderr)
        print()


def main():
    parser = argparse.ArgumentParser(
        description="Create PingCode bug (Simplified for AI Agent)"
    )

    # Initialization
    parser.add_argument("--init", action="store_true",
                        help="Initialize configuration")
    parser.add_argument("--workspace-id", type=str,
                        help="Workspace ID (required for --init or creation)")
    parser.add_argument("--url", type=str,
                        help="PingCode URL to auto-extract workspace_id (for --init only)")

    # Bug creation
    parser.add_argument("--data", type=str,
                        help="JSON string with all field data (required for creation)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview only, do not create")

    args = parser.parse_args()

    # Check environment
    check_environment()

    # Get user email from environment
    user_email = os.environ.get("XHS_USER_EMAIL")
    if not user_email:
        print("ERROR: Environment variable XHS_USER_EMAIL is not set")
        print("Please set it: export XHS_USER_EMAIL=your@xiaohongshu.com")
        return 1

    # Parse URL if provided
    url_info = None
    if args.url:
        url_info = parse_pingcode_url(args.url)

        if url_info["url_type"] == "unknown":
            print(f"ERROR: Invalid PingCode URL: {args.url}")
            print("Expected format: https://pingcode2.devops.xiaohongshu.com/my-space/{{workspace_id}}/...")
            return 1

    # Handle initialization mode
    if args.init:
        # Determine workspace_id: explicit > URL > error
        workspace_id = args.workspace_id
        if not workspace_id and url_info:
            workspace_id = url_info["workspace_id"]
            if workspace_id:
                print(f"ℹ Extracted workspace_id from URL: {workspace_id}")

        if not workspace_id:
            print("ERROR: Please provide --workspace-id or --url for initialization")
            print("Example with URL: python create_bug.py --init --url 'https://pingcode2.devops.xiaohongshu.com/my-space/60/...'")
            print("Example with ID:  python create_bug.py --init --workspace-id 60")
            return 1

        init_config(workspace_id, user_email)
        return 0

    # Load configuration
    config = load_config()
    if not config:
        print("ERROR: Configuration not found. Initialization required.")
        print("Please run: python create_bug.py --init --workspace-id <workspace_id>")
        print("Example: python create_bug.py --init --workspace-id 60")
        return 1

    # Use workspace-id from args or default to first workspace
    workspace_id = args.workspace_id
    if not workspace_id:
        workspace_ids = list(config["workspaces"].keys())
        if not workspace_ids:
            print("ERROR: No workspace configured. Please run --init first.")
            return 1
        workspace_id = workspace_ids[0]

    # Get workspace-specific config
    workspace_config = config["workspaces"].get(workspace_id)
    if not workspace_config:
        print(f"ERROR: Workspace {workspace_id} not found in config.")
        print(f"Please run: python create_bug.py --init --workspace-id {workspace_id}")
        return 1

    workspace_name = workspace_config.get("name", workspace_id)

    # Create client
    client = PingCodeClient(user_email)

    # Fetch form to get subtype ID and update formMeta
    form_meta_response = client.get_form(workspace_id)
    if not form_meta_response:
        print("ERROR: Failed to fetch form metadata")
        return 1

    subtype_id = form_meta_response.get("subTypeId")
    if not subtype_id:
        print("ERROR: Failed to get subTypeId from form metadata")
        return 1

    # Update formMeta in config (in case fields changed)
    workspace_config["formMeta"] = extract_form_meta(form_meta_response)

    # Validate --data is provided
    if not args.data:
        print("ERROR: --data is required for creating a bug")
        print("Example: python create_bug.py --workspace-id 60 --data '{\"name\":\"Bug标题\",...}'")
        parser.print_help()
        return 1

    # Parse JSON data
    try:
        user_data = json.loads(args.data)
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON in --data: {e}")
        return 1

    # Convert user data to API format with proper field type conversion
    form_data = convert_user_data_to_api_format(user_data, form_meta_response, client)

    # Ensure workSpaceId and subTypeId are set
    form_data["workSpaceId"] = workspace_id
    form_data["subTypeId"] = str(subtype_id)

    # Display form data (converted format)
    display_form_data(form_data, workspace_name)

    # Dry run mode
    if args.dry_run:
        print("\n[Dry run mode] 不会实际创建")
        return 0

    # Create bug
    print("\n创建 PingCode Bug 中...")
    result = client.create_bug(workspace_id, subtype_id, form_data)

    if result:
        print(f"\n✅ PingCode Bug 创建成功")
        print(f"ID: {result['id']}")
        print(f"URL: {result['url']}")

        # Update workspace name from response
        if 'workSpaceName' in result:
            workspace_config['name'] = result['workSpaceName']
            print(f"✓ 所属空间: {result['workSpaceName']}")

        # Update lastCreated
        readable_map = result.get('readableMap', {})
        update_last_created(config, workspace_id, form_data, readable_map)
        print(f"✓ Configuration saved to {CONFIG_PATH}")

        return 0
    else:
        print("\n❌ 创建失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())

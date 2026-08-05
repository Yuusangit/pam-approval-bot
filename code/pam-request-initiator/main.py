from flask import Request
import base64
import json
import os
import requests
import hashlib
import yaml
import time
from google.auth import default
from google.auth.transport.requests import Request as AuthRequest
from google.cloud import storage
import csv
from io import StringIO
from datetime import datetime
import pytz
from cryptography.fernet import Fernet, InvalidToken
from functools import lru_cache

# ============================================================================
# GOOGLE CLOUD STORAGE - SQUAD DATA
# ============================================================================

BUCKET_NAME = 'pam-squad-config'

@lru_cache(maxsize=2)
def get_squad_data_from_gcs(cache_key=None):
    """
    Load squad data from GCS with caching
    cache_key: Used to bust cache every 5 minutes (sync interval)

    Returns: {
        'squads': {squad_id: squad_data},
        'members': {email: member_data}
    }
    """
    try:
        client = storage.Client()
        bucket = client.bucket(BUCKET_NAME)

        # Load Squads CSV
        squads_blob = bucket.blob('squads.csv')
        squads_content = squads_blob.download_as_text()
        squads_reader = csv.DictReader(StringIO(squads_content))

        squads_dict = {}
        for row in squads_reader:
            squad_id = row.get('squad_id', '').strip()
            if squad_id:  # Skip empty rows
                squads_dict[squad_id] = {
                    'squad_id': squad_id,
                    'squad_name': row.get('squad_name', '').strip(),
                    'leader_email': row.get('leader_email', '').strip(),
                    'leader_user_id': row.get('leader_user_id', '').strip()
                }

        print(f"Loaded {len(squads_dict)} squads from GCS")

        # Load Members CSV
        members_blob = bucket.blob('members.csv')
        members_content = members_blob.download_as_text()
        members_reader = csv.DictReader(StringIO(members_content))

        members_dict = {}
        for row in members_reader:
            email = row.get('email', '').strip().lower()
            if email:  # Skip empty rows
                members_dict[email] = {
                    'email': row.get('email', '').strip(),
                    'user_id': row.get('user_id', '').strip(),
                    'squad_id': row.get('squad_id', '').strip(),
                    'role': row.get('role', '').strip()
                }

        print(f"Loaded {len(members_dict)} members from GCS")

        return {
            'squads': squads_dict,
            'members': members_dict
        }

    except Exception as e:
        print(f"Error loading squad data from GCS: {e}")
        return {'squads': {}, 'members': {}}

def get_user_squad(email):
    """
    Lookup user's squad from GCS data

    Returns: dict with squad info or None
    {
        'squad_id': 'customer-platform',
        'squad_name': 'Customer Platform Squad',
        'leader_email': 'person14@example.com',
        'leader_user_id': 'users/000000000000000000000',
        'is_leader': False,
        'user_role': 'engineer'
    }
    """
    # Cache for 5 minutes (same as sync interval)
    cache_key = int(time.time() / 300)
    data = get_squad_data_from_gcs(cache_key)

    email_lower = email.lower()

    # Step 1: Check if user is in Members sheet
    if email_lower in data['members']:
        member = data['members'][email_lower]
        squad_id = member['squad_id']

        if squad_id in data['squads']:
            squad = data['squads'][squad_id]
            return {
                'squad_id': squad['squad_id'],
                'squad_name': squad['squad_name'],
                'leader_email': squad['leader_email'],
                'leader_user_id': squad['leader_user_id'],
                'is_leader': False,
                'user_role': member['role']
            }

    # Step 2: Check if user is a leader (in Squads but not in Members)
    for squad_id, squad in data['squads'].items():
        if squad['leader_email'].lower() == email_lower:
            return {
                'squad_id': squad['squad_id'],
                'squad_name': squad['squad_name'],
                'leader_email': squad['leader_email'],
                'leader_user_id': squad['leader_user_id'],
                'is_leader': True,
                'user_role': 'leader'
            }

    # Not found
    print(f"User {email} not found in any squad")
    return None

# ============================================================================
# CRYPTO UTILITIES
# ============================================================================

TOKEN_EXPIRY_SECONDS = 86400

def get_encryption_key():
    """Get encryption key from environment variable"""
    key = os.getenv("pam-encryption-key")
    if not key:
        raise ValueError("Encryption key not found!")
    if len(key) != 44 or not key.endswith('='):
        raise ValueError(f"Invalid Fernet key format.")
    return key.encode()

def create_encrypted_token(data_dict):
    """Create encrypted token from data dictionary"""
    try:
        key = get_encryption_key()
        fernet = Fernet(key)
        data_with_meta = data_dict.copy()
        data_with_meta["_created_at"] = int(time.time())
        data_with_meta["_expires_at"] = int(time.time()) + TOKEN_EXPIRY_SECONDS
        json_data = json.dumps(data_with_meta, ensure_ascii=False)
        encrypted_token = fernet.encrypt(json_data.encode('utf-8'))
        return encrypted_token.decode('utf-8')
    except Exception as e:
        print(f"Encryption error: {e}")
        raise ValueError(f"Failed to create encrypted token: {e}")

def build_encrypted_url(base_url, data_dict):
    """Build URL with encrypted token"""
    encrypted_token = create_encrypted_token(data_dict)
    return f"{base_url}/{encrypted_token}"

# ============================================================================
# L1 CONFIG (YAML-based for role teams)
# ============================================================================

def load_l1_config():
    """Load L1 approver configuration from YAML file"""
    try:
        with open('L1.yaml', 'r') as file:
            config = yaml.safe_load(file)
            return config.get('approver_groups', {})
    except Exception as e:
        print(f"Error loading L1.yaml: {e}")
        return {}

def determine_l1_approvers(entitlement_name, requester_email):
    """
    Determine L1 approvers with final logic:

    Priority 1: Role-based suffixes (-dba, -sec, -tld, -sre)
      -> Always mention specialized role teams

    Priority 2: Squad-based suffix (-saa)
      -> Mention squad leader (with anomaly detection)

    Priority 3: Unknown/no suffix
      -> L2 escalation (should not happen due to entitlement enforcement)

    Returns: {
        'approvers': [list of approvers],
        'approval_type': 'role_based' | 'squad_based' | 'l2_escalation',
        'approver_group': str,
        'reason': str
    }
    """

    l1_config = load_l1_config()

    # ===== PRIORITY 1: ROLE-BASED SUFFIXES =====
    # These ALWAYS go to specialized teams, regardless of squad membership

    role_suffix_mapping = {
        '-dba': ('dba_team', 'Database access requires DBA team approval'),
        '-sec': ('security_team', 'Security entitlement requires security team approval'),
        '-tld': ('tech_team', 'Tech lead entitlement requires tech team approval'),
        '-sre': ('sre_team', 'SRE entitlement requires SRE team approval'),
    }

    for suffix, (team_key, reason) in role_suffix_mapping.items():
        if entitlement_name.endswith(suffix):
            approvers = l1_config.get(team_key, [])

            if not approvers:
                print(f"ERROR: No approvers configured for {team_key}")
                return {
                    'approvers': None,
                    'approval_type': 'l2_escalation',
                    'approver_group': 'l2_sre',
                    'reason': f'Configuration error: No {team_key} approvers'
                }

            return {
                'approvers': approvers,
                'approval_type': 'role_based',
                'approver_group': team_key,
                'reason': reason
            }

    # ===== PRIORITY 2: SQUAD-BASED SUFFIX (-saa) =====
    # Only squad MEMBERS should request -saa (not leaders)

    if entitlement_name.endswith('-saa'):
        user_squad = get_user_squad(requester_email)

        if not user_squad:
            # ANOMALY: Non-squad member requesting -saa
            # Should be blocked by entitlement enforcement
            print(f"ANOMALY: Non-squad member requesting -saa: {requester_email}")
            return {
                'approvers': None,
                'approval_type': 'l2_escalation',
                'approver_group': 'l2_sre',
                'reason': f'ANOMALY: {requester_email} not in any squad (enforcement bypass?)'
            }

        if user_squad['is_leader']:
            # ANOMALY: Squad leader requesting -saa
            # Should be blocked by entitlement enforcement (leaders use -tld)
            print(f"ANOMALY: Squad leader requesting -saa: {requester_email}")
            return {
                'approvers': None,
                'approval_type': 'l2_escalation',
                'approver_group': 'l2_sre',
                'reason': f'ANOMALY: {requester_email} is squad leader (should use -tld)'
            }

        # NORMAL FLOW: Squad member requesting -saa
        return {
            'approvers': [{
                'id': user_squad['leader_user_id'],
                'email': user_squad['leader_email']
            }],
            'approval_type': 'squad_based',
            'approver_group': user_squad['squad_id'],
            'squad_name': user_squad['squad_name'],
            'reason': f'Squad approval - {user_squad["squad_name"]} leader'
        }

    # ===== PRIORITY 3: UNKNOWN SUFFIX =====
    # Should not happen due to entitlement enforcement

    print(f"ANOMALY: Unknown entitlement suffix: {entitlement_name}")
    return {
        'approvers': None,
        'approval_type': 'l2_escalation',
        'approver_group': 'l2_sre',
        'reason': f'Unknown entitlement suffix for {entitlement_name}'
    }

def format_mentions(approvers):
    """Format approver user IDs as mentions for Google Chat"""
    if not approvers:
        return "No approvers found"

    mentions = []
    for approver in approvers:
        user_id = approver.get('id', '')

        # Auto-fix common typo: user/ -> users/
        if user_id.startswith('user/') and not user_id.startswith('users/'):
            user_id = user_id.replace('user/', 'users/', 1)
            print(f"Auto-fixed user ID: {approver.get('email')}")

        # Validation
        if not user_id.startswith('users/'):
            print(f"Invalid user ID for {approver.get('email')}: {user_id}")
            continue

        mentions.append(f"<{user_id}>")

    return " ".join(mentions) if mentions else "No valid approvers"

# ============================================================================
# MAIN FUNCTION
# ============================================================================

def main(request: Request):
    envelope = request.get_json()
    if not envelope or "message" not in envelope or "data" not in envelope["message"]:
        return "Bad Request: Invalid Pub/Sub message format", 400

    # Parse Pub/Sub message
    pubsub_data = base64.b64decode(envelope["message"]["data"]).decode("utf-8")
    log_entry = json.loads(pubsub_data)
    payload = log_entry.get("protoPayload", {})
    method_name = payload.get("methodName", "")

    # Only process CreateGrant events
    if "CreateGrant" not in method_name:
        print("Not a CreateGrant event")
        return "", 204

    # Extract grant information
    email = payload.get("authenticationInfo", {}).get("principalEmail", "unknown")
    resource_name = payload.get("resourceName", "unknown")
    duration_raw = payload.get("request", {}).get("grant", {}).get("requestedDuration", "0s")
    justification = payload.get("request", {}).get("grant", {}).get("justification", {}).get("unstructuredJustification", "None")
    role_bindings = payload.get("response", {}).get("privilegedAccess", {}).get("gcpIamAccess", {}).get("roleBindings", [])

    # Parse duration
    seconds = int(duration_raw.replace("s", "")) if "s" in duration_raw else 0
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    duration_str = f"{hours}h {minutes}m"

    # Grant ID & Project ID
    grant_full_name = payload.get("response", {}).get("name", "")
    grant_id = grant_full_name.split("/")[-1]
    project_id = resource_name.split("/")[1]
    entitlement_name = resource_name.split("/")[-1]

    # Extract roles
    role_lines = [f"- {rb.get('role')}" for rb in role_bindings]
    role_list_html = "<br>".join(role_lines)
    roles_array = [rb.get('role') for rb in role_bindings if rb.get('role')]

    # Timestamp in local time
    now_utc = datetime.utcnow()
    local_tz = pytz.timezone("Asia/Jakarta")
    now_local = now_utc.replace(tzinfo=pytz.utc).astimezone(local_tz)
    timestamp_str = now_local.strftime("%Y-%m-%d %H:%M:%S")

    # ===== DETERMINE L1 APPROVERS =====
    print(f"Processing request from {email} for {entitlement_name}")

    approval_info = determine_l1_approvers(entitlement_name, email)

    print(f"Approval routing: {approval_info['approval_type']}")
    print(f"   Reason: {approval_info['reason']}")

    # Handle L2 escalation (anomaly cases)
    if approval_info['approval_type'] == 'l2_escalation':
        print(f"L2 escalation needed: {approval_info['reason']}")
        # For now, return error
        # TODO: Implement direct L2 notification flow if needed
        return f"L2 escalation required: {approval_info['reason']}", 400

    l1_approvers = approval_info['approvers']
    approver_group = approval_info['approver_group']
    l1_mentions = format_mentions(l1_approvers)

    # Approval type label for UI
    approval_type_label = approval_info['approval_type'].upper().replace('_', ' ')
    if approval_info['approval_type'] == 'squad_based':
        approval_type_label = f"SQUAD BASED ({approval_info.get('squad_name', 'Unknown Squad')})"

    # L1 Handler URL
    l1_handler_base_url = "https://pam-l1-handler-XXXXXXXXXXXX.asia-southeast2.run.app/auth"

    # Use Chat API with service account token
    credentials, _ = default(scopes=["https://www.googleapis.com/auth/chat.bot"])
    credentials.refresh(AuthRequest())
    access_token = credentials.token

    space_id = "spaces/REPLACE_WITH_YOUR_SPACE_ID"
    thread_key = hashlib.md5(grant_id.encode()).hexdigest()

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8"
    }

    # === STEP 1: Send info message ===
    info_message = {
        "thread": {"threadKey": thread_key},
        "text": f"L1 Approval Required ({approval_type_label})\n{l1_mentions}\n\n{approval_info['reason']}\n\nPlease review and approve/reject this PAM request.",
        "cards": [{
            "header": {
                "title": "PAM Access Request",
                "subtitle": f"Project: {project_id}"
            },
            "sections": [{
                "widgets": [
                    {"keyValue": {"topLabel": "Grant ID", "content": grant_id}},
                    {"keyValue": {"topLabel": "Requester", "content": email}},
                    {"keyValue": {"topLabel": "Entitlement", "content": resource_name}},
                    {"keyValue": {"topLabel": "Approval Type", "content": approval_type_label}},
                    {"keyValue": {"topLabel": "Approver Group", "content": f"{approver_group} ({len(l1_approvers)} approver(s))"}},
                    {"textParagraph": {"text": f"<b>Roles Requested:</b><br>{role_list_html}"}},
                    {"keyValue": {"topLabel": "Duration", "content": duration_str}},
                    {"keyValue": {"topLabel": "Justification", "content": justification}},
                    {"keyValue": {"topLabel": "Requested At", "content": timestamp_str}}
                ]
            }]
        }]
    }

    url = f"https://chat.googleapis.com/v1/{space_id}/messages"
    response = requests.post(url, headers=headers, json=info_message)

    if response.status_code != 200:
        print("Failed to send info message:", response.text)
        return "Error sending info message", 500

    thread_name = response.json().get("thread", {}).get("name", "")
    if not thread_name:
        return "No thread name returned", 500

    # ===== Build encrypted URLs =====
    approve_params = {
        "grant_fullname": grant_full_name,
        "action": "approve",
        "thread": thread_name,
        "grant_id": grant_id,
        "approver_group": approver_group,
        "approval_type": approval_info['approval_type'],
        "space_id": space_id,
        "requester": email,
        "entitlement": resource_name,
        "duration": duration_str,
        "justification": justification,
        "requested_at": timestamp_str,
        "roles": roles_array
    }

    reject_params = approve_params.copy()
    reject_params["action"] = "reject"

    try:
        approve_url = build_encrypted_url(l1_handler_base_url, approve_params)
        reject_url = build_encrypted_url(l1_handler_base_url, reject_params)
        print(f"Encrypted URLs generated")
    except ValueError as e:
        print(f"Failed to generate encrypted tokens: {e}")
        return "Encryption key not configured", 500

    # === STEP 2: Send buttons ===
    buttons_message = {
        "thread": {"name": thread_name},
        "cards": [{
            "sections": [{
                "widgets": [{
                    "buttons": [
                        {
                            "textButton": {
                                "text": "L1 APPROVE",
                                "onClick": {"openLink": {"url": approve_url}}
                            }
                        },
                        {
                            "textButton": {
                                "text": "L1 REJECT",
                                "onClick": {"openLink": {"url": reject_url}}
                            }
                        }
                    ]
                }]
            }]
        }]
    }

    button_response = requests.post(
        f"{url}?messageReplyOption=REPLY_MESSAGE_FALLBACK_TO_NEW_THREAD",
        headers=headers,
        json=buttons_message
    )

    if button_response.status_code != 200:
        print("Failed to send buttons:", button_response.text)
        return "Error sending buttons", 500

    print(f"PAM request sent successfully")
    print(f"   Grant ID: {grant_id}")
    print(f"   Approval Type: {approval_info['approval_type']}")
    print(f"   Approver Group: {approver_group}")
    print(f"   Thread: {thread_name}")

    return "Approval request sent", 200

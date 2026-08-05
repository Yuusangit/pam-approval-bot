from flask import Request
import functions_framework
import requests
import json
import os
import yaml
import pytz
import time
from urllib.parse import urlencode
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from google.auth import default
from google.auth.transport.requests import Request as AuthRequest
from datetime import datetime
from cryptography.fernet import Fernet, InvalidToken
from google.cloud import storage
import csv
from io import StringIO
from functools import lru_cache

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

def decrypt_token(encrypted_token, validate_expiry=True):
    """Decrypt and validate encrypted token"""
    try:
        key = get_encryption_key()
        fernet = Fernet(key)

        decrypted_data = fernet.decrypt(encrypted_token.encode('utf-8'))
        data_dict = json.loads(decrypted_data.decode('utf-8'))

        if validate_expiry:
            expires_at = data_dict.get("_expires_at", 0)
            current_time = int(time.time())

            if current_time > expires_at:
                time_expired = current_time - expires_at
                hours_expired = time_expired / 3600
                raise ValueError(
                    f"Token expired {hours_expired:.1f} hours ago. "
                    "Please request a new approval."
                )

        data_dict.pop("_created_at", None)
        data_dict.pop("_expires_at", None)

        return data_dict

    except InvalidToken:
        raise ValueError("Invalid token - possible tampering or corruption detected")
    except json.JSONDecodeError:
        raise ValueError("Token contains invalid data format")
    except Exception as e:
        raise ValueError(f"Decryption failed: {e}")

def validate_token_age(encrypted_token):
    """Check how old a token is without fully decrypting"""
    try:
        data = decrypt_token(encrypted_token, validate_expiry=False)
        created_at = data.get("_created_at", 0)
        expires_at = data.get("_expires_at", 0)
        current_time = int(time.time())

        age_seconds = current_time - created_at
        remaining_seconds = expires_at - current_time

        return {
            "age_hours": age_seconds / 3600,
            "remaining_hours": remaining_seconds / 3600,
            "is_expired": remaining_seconds < 0,
            "created_at": created_at,
            "expires_at": expires_at
        }
    except Exception as e:
        return {"error": str(e)}

def build_encrypted_url(base_url, data_dict):
    """Build URL with encrypted token"""
    encrypted_token = create_encrypted_token(data_dict)
    return f"{base_url}/{encrypted_token}"

# ============================================================================
# SQUAD DATA FROM GCS
# ============================================================================

BUCKET_NAME = 'pam-squad-config'

@lru_cache(maxsize=2)
def get_squad_data_from_gcs(cache_key=None):
    """
    Load squad data from GCS with caching
    Returns: {squad_id: {squad_name, leader_email, leader_user_id}}
    """
    try:
        client = storage.Client()
        bucket = client.bucket(BUCKET_NAME)

        squads_blob = bucket.blob('squads.csv')
        squads_content = squads_blob.download_as_text()
        squads_reader = csv.DictReader(StringIO(squads_content))

        squads_dict = {}
        for row in squads_reader:
            squad_id = row.get('squad_id', '').strip()
            if squad_id:
                squads_dict[squad_id] = {
                    'squad_id': squad_id,
                    'squad_name': row.get('squad_name', '').strip(),
                    'leader_email': row.get('leader_email', '').strip(),
                    'leader_user_id': row.get('leader_user_id', '').strip()
                }

        print(f"Loaded {len(squads_dict)} squads from GCS")
        return squads_dict

    except Exception as e:
        print(f"Error loading squad data from GCS: {e}")
        return {}

def is_squad_leader_authorized(user_email, squad_id):
    """Check if user is the leader of the given squad"""
    cache_key = int(time.time() / 300)  # 5-min cache
    squads = get_squad_data_from_gcs(cache_key)

    if squad_id not in squads:
        print(f"Squad {squad_id} not found in GCS data")
        return False

    squad = squads[squad_id]
    is_authorized = squad['leader_email'].lower() == user_email.lower()

    if is_authorized:
        print(f"{user_email} is leader of {squad['squad_name']}")
    else:
        print(f"{user_email} is NOT leader of {squad['squad_name']} (actual leader: {squad['leader_email']})")

    return is_authorized

# ============================================================================
# CONFIG LOADING
# ============================================================================

# ENV config for OAuth
CLIENT_ID = os.getenv("client-id-pam")
CLIENT_SECRET = os.getenv("client-secret-pam")
REDIRECT_URI = os.getenv("redirect-url-l1")
OAUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPES = ["openid", "email", "profile"]

# L2 Handler URL
L2_HANDLER_BASE_URL = "https://pam-final-executor-XXXXXXXXXXXX.asia-southeast2.run.app/auth"

def load_l1_config():
    """Load L1 config from YAML (for role-based teams)"""
    try:
        with open('L1.yaml', 'r') as file:
            return yaml.safe_load(file).get('approver_groups', {})
    except Exception as e:
        print(f"Error loading L1.yaml: {e}")
        return {}

def load_l2_config():
    """Load L2 config from YAML"""
    try:
        with open('L2.yaml', 'r') as file:
            return yaml.safe_load(file).get('l2_approvers', [])
    except Exception as e:
        print(f"Error loading L2.yaml: {e}")
        return []

def send_chat_message(space_id, message_content, reply_option=False):
    """Send message to Google Chat using Chat API with service account"""
    try:
        credentials, _ = default(scopes=["https://www.googleapis.com/auth/chat.bot"])
        credentials.refresh(AuthRequest())
        access_token = credentials.token
        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json; charset=UTF-8"}
        url = f"https://chat.googleapis.com/v1/{space_id}/messages"
        if reply_option:
            url = f"{url}?messageReplyOption=REPLY_MESSAGE_FALLBACK_TO_NEW_THREAD"
        return requests.post(url, headers=headers, json=message_content)
    except Exception as e:
        print(f"Error sending chat message: {e}")
        return None

# ============================================================================
# MAIN FUNCTION
# ============================================================================

@functions_framework.http
def main(request: Request):
    path = request.path

    # === Handle OAuth callback ===
    if path == "/oauth2/callback":
        code = request.args.get("code")
        state = request.args.get("state")
        if not code or not state:
            return "Missing code or state", 400

        # Decrypt state
        try:
            grant_info = json.loads(state)
            encrypted_token = grant_info.get("token")

            if not encrypted_token:
                return "Missing encrypted token in state", 400

            print(f"Decrypting token from OAuth callback...")
            params = decrypt_token(encrypted_token, validate_expiry=True)
            print(f"Token decrypted successfully")

        except ValueError as e:
            print(f"SECURITY ALERT: Token validation failed - {e}")
            return f"Invalid or expired token: {e}", 403
        except Exception as e:
            print(f"Error processing token: {e}")
            return "Invalid state", 400

        # Extract parameters
        grant_id = params.get("grant_id")
        action = params.get("action")
        thread = params.get("thread")
        grant_fullname = params.get("grant_fullname")
        approver_group = params.get("approver_group")
        approval_type = params.get("approval_type")
        space_id = params.get("space_id")
        requester = params.get("requester")
        entitlement = params.get("entitlement")
        duration = params.get("duration")
        justification = params.get("justification")
        requested_at = params.get("requested_at")
        roles = params.get("roles", [])

        # Exchange code for token
        token_resp = requests.post(TOKEN_URL, data={
            "code": code,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code"
        })
        tokens = token_resp.json()

        # Validate ID token
        id_info = id_token.verify_oauth2_token(tokens["id_token"], google_requests.Request(), CLIENT_ID)
        user_email = id_info.get("email")
        user_name = id_info.get("name", user_email)

        # ===== SECURITY: User Authorization =====
        print(f"Checking authorization for {user_email}")
        print(f"   Approver group: {approver_group}")
        print(f"   Approval type: {approval_type}")

        l1_config = load_l1_config()
        user_authorized = False

        # Check if this is a role-based or squad-based approval
        if approver_group in l1_config:
            # Role-based: Check L1.yaml
            authorized_approvers = l1_config.get(approver_group, [])
            user_authorized = any(a["email"].lower() == user_email.lower() for a in authorized_approvers)
            print(f"Authorization check (role-based): {approver_group}")
            if user_authorized:
                print(f"{user_email} found in L1.yaml {approver_group}")
            else:
                print(f"{user_email} NOT found in L1.yaml {approver_group}")
        else:
            # Squad-based: Check Google Sheets via GCS
            print(f"Authorization check (squad-based): {approver_group}")
            user_authorized = is_squad_leader_authorized(user_email, approver_group)

        now_str = datetime.now(pytz.timezone("Asia/Jakarta")).strftime("%Y-%m-%d %H:%M:%S")

        if not user_authorized:
            print(f"Unauthorized L1 approval attempt by {user_email} for group {approver_group}")
            msg = {
                "thread": {"name": thread},
                "text": f"Unauthorized L1 Action\n{user_email} is not allowed to {action} at layer 1 for group {approver_group}.\n{now_str}"
            }
            send_chat_message(space_id, msg, reply_option=True)
            return auto_close_html(f"{user_email} does not have access")

        print(f"Authorization passed for {user_email} - {action} on grant {grant_id}")

        # === If L1 Reject ===
        if action == "reject":
            msg = {
                "thread": {"name": thread},
                "text": f"L1 REJECTED\n{user_email} rejected this request.\n{now_str}"
            }
            send_chat_message(space_id, msg, reply_option=True)

            l2_approvers = load_l2_config()
            mentions = " ".join([f"<{a['id']}>" for a in l2_approvers])

            # Build encrypted URL for L2
            l2_reject_params = {
                "grant_fullname": grant_fullname,
                "action": "deny",
                "thread": thread,
                "grant_id": grant_id,
                "space_id": space_id,
                "requester": requester,
                "entitlement": entitlement,
                "duration": duration,
                "justification": justification,
                "requested_at": requested_at,
                "l1_approver": user_name,
                "l1_email": user_email,
                "l1_approved_at": now_str,
                "l1_action": "reject",
                "roles": roles
            }

            l2_reject_url = build_encrypted_url(L2_HANDLER_BASE_URL, l2_reject_params)

            l2_msg = {
                "thread": {"name": thread},
                "text": f"L2 Final Review Required (Rejection Only)\n{mentions}",
                "cards": [{
                    "sections": [{
                        "widgets": [{
                            "buttons": [{
                                "textButton": {
                                    "text": "L2 FINAL REJECT",
                                    "onClick": {"openLink": {"url": l2_reject_url}}
                                }
                            }]
                        }]
                    }]
                }]
            }
            send_chat_message(space_id, l2_msg, reply_option=True)
            return auto_close_html("L1 reject processed")

        # === If L1 Approve ===
        elif action == "approve":
            msg = {
                "thread": {"name": thread},
                "text": f"L1 APPROVED\n{user_email} approved this request.\n{now_str}"
            }
            send_chat_message(space_id, msg, reply_option=True)

            l2_approvers = load_l2_config()
            mentions = " ".join([f"<{a['id']}>" for a in l2_approvers])

            # Build encrypted URLs for L2
            l2_approve_params = {
                "grant_fullname": grant_fullname,
                "action": "approve",
                "thread": thread,
                "grant_id": grant_id,
                "space_id": space_id,
                "requester": requester,
                "entitlement": entitlement,
                "duration": duration,
                "justification": justification,
                "requested_at": requested_at,
                "l1_approver": user_name,
                "l1_email": user_email,
                "l1_approved_at": now_str,
                "l1_action": "approve",
                "roles": roles
            }

            l2_reject_params = l2_approve_params.copy()
            l2_reject_params["action"] = "deny"

            l2_approve_url = build_encrypted_url(L2_HANDLER_BASE_URL, l2_approve_params)
            l2_reject_url = build_encrypted_url(L2_HANDLER_BASE_URL, l2_reject_params)

            l2_msg = {
                "thread": {"name": thread},
                "text": f"L2 Final Review Required\n{mentions}",
                "cards": [{
                    "sections": [{
                        "widgets": [{
                            "buttons": [
                                {
                                    "textButton": {
                                        "text": "L2 FINAL APPROVE",
                                        "onClick": {"openLink": {"url": l2_approve_url}}
                                    }
                                },
                                {
                                    "textButton": {
                                        "text": "L2 FINAL REJECT",
                                        "onClick": {"openLink": {"url": l2_reject_url}}
                                    }
                                }
                            ]
                        }]
                    }]
                }]
            }
            send_chat_message(space_id, l2_msg, reply_option=True)
            return auto_close_html("L1 approve processed")

        return "Invalid action", 400

    # === Initiate OAuth flow ===
    else:
        # Extract encrypted token from URL path: /auth/{token}
        path_parts = path.split('/')

        if len(path_parts) < 3:
            return "Invalid URL format. Expected: /auth/{encrypted_token}", 400

        encrypted_token = path_parts[2]

        try:
            print(f"Decrypting token from URL: {encrypted_token[:20]}...")
            params = decrypt_token(encrypted_token, validate_expiry=True)

            token_age = validate_token_age(encrypted_token)
            print(f"Token valid. Age: {token_age.get('age_hours', 0):.2f}h, Remaining: {token_age.get('remaining_hours', 0):.2f}h")

        except ValueError as e:
            print(f"SECURITY ALERT: Invalid token - {e}")
            return f"<html><body><h2>Invalid or Expired Token</h2><p>{e}</p><p>Please request a new approval.</p></body></html>", 403

        # Build state with encrypted token
        state = json.dumps({"token": encrypted_token})

        oauth_params = {
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT_URI,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "state": state,
            "access_type": "offline",
            "prompt": "consent",
        }
        oauth_url = f"{OAUTH_URL}?{urlencode(oauth_params)}"
        return f'<html><meta http-equiv="refresh" content="0;url={oauth_url}"></html>'

def auto_close_html(message):
    return f"""
    <html>
        <body>
            <p>{message}</p>
            <script>setTimeout(() => window.close(), 2000);</script>
        </body>
    </html>
    """

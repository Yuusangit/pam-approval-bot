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
import logging
import sys
from cryptography.fernet import Fernet, InvalidToken

# ============================================================================
# CRYPTO UTILITIES (embedded in main.py)
# ============================================================================

# Token expiry: 24 hours (86400 seconds)
TOKEN_EXPIRY_SECONDS = 86400

def get_encryption_key():
    """Get encryption key from environment variable"""
    key = os.getenv("pam-encryption-key")

    if not key:
        raise ValueError(
            "Encryption key not found!\n"
            "Make sure 'pam-encryption-key' is set as environment variable."
        )

    if len(key) != 44 or not key.endswith('='):
        raise ValueError(f"Invalid Fernet key format. Expected 44 characters ending with '='.")

    return key.encode()

def decrypt_token(encrypted_token, validate_expiry=True):
    """Decrypt and validate encrypted token"""
    try:
        key = get_encryption_key()
        fernet = Fernet(key)

        # Decrypt
        decrypted_data = fernet.decrypt(encrypted_token.encode('utf-8'))
        data_dict = json.loads(decrypted_data.decode('utf-8'))

        # Validate expiry if requested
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

        # Remove metadata before returning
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
    """Check how old a token is"""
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
            "is_expired": remaining_seconds < 0
        }
    except Exception as e:
        return {"error": str(e)}

# ============================================================================
# MAIN FUNCTION
# ============================================================================

# Logging Setup
logging.basicConfig(level=logging.INFO, format='%(message)s', stream=sys.stdout)
main_logger = logging.getLogger('pam_workflow')

# OAuth Config
CLIENT_ID = os.getenv("client-id-pam")
CLIENT_SECRET = os.getenv("client-secret-pam")
REDIRECT_URI = os.getenv("redirect-url-l2")
OAUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPES = ["openid", "email", "profile", "https://www.googleapis.com/auth/cloud-platform"]

def send_coralogix_log(audit_log):
    """Send structured log to Coralogix using HTTP API"""
    coralogix_private_key = os.getenv('coralogix-private-key')
    coralogix_url = "https://ingress.ap3.coralogix.com/logs/v1/singles"

    if not coralogix_private_key:
        main_logger.warning("coralogix-private-key not set. Skipping Coralogix logging.")
        return False

    try:
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {coralogix_private_key}'
        }

        payload = [{
            "applicationName": "PAM-System",
            "subsystemName": "PAM-GCP",
            "text": json.dumps(audit_log, ensure_ascii=False)
        }]

        response = requests.post(coralogix_url, headers=headers, json=payload, timeout=30)

        if response.status_code == 200:
            main_logger.info(f"Coralogix audit log sent for grant: {audit_log.get('grant_id')}")
            return True
        else:
            main_logger.error(f"Coralogix failed. Status: {response.status_code}")
            return False

    except Exception as e:
        main_logger.error(f"Error sending to Coralogix: {e}")
        return False

def load_l2_config():
    try:
        with open('L2.yaml', 'r') as file:
            return yaml.safe_load(file).get('l2_approvers', [])
    except Exception as e:
        main_logger.error(f"Error loading L2.yaml: {e}")
        return []

def send_chat_message(space_id, message_content, reply_option=False):
    try:
        credentials, _ = default(scopes=["https://www.googleapis.com/auth/chat.bot"])
        credentials.refresh(AuthRequest())
        access_token = credentials.token
        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json; charset=UTF-8"}
        url = f"https://chat.googleapis.com/v1/{space_id}/messages"
        if reply_option:
            url = f"{url}?messageReplyOption=REPLY_MESSAGE_FALLBACK_TO_NEW_THREAD"
        response = requests.post(url, headers=headers, json=message_content)
        return response.status_code == 200
    except Exception as e:
        main_logger.error(f"Error sending chat message: {e}")
        return False

@functions_framework.http
def main(request: Request):
    path = request.path

    if path.startswith("/oauth2/callback"):
        try:
            code = request.args.get("code")
            state = request.args.get("state")

            if not code or not state:
                main_logger.error("Missing code or state")
                return "Missing code or state", 400

            try:
                grant_info = json.loads(state)
                encrypted_token = grant_info.get("token")

                if not encrypted_token:
                    return "Missing encrypted token", 400

            except Exception:
                main_logger.error("Invalid state parameter")
                return "Invalid state", 400

            # ===== SECURITY: Decrypt and validate token =====
            try:
                main_logger.info("Decrypting token from OAuth callback...")
                params = decrypt_token(encrypted_token, validate_expiry=True)
                main_logger.info("Token decrypted successfully")
            except ValueError as e:
                main_logger.error(f"Token validation failed - {e}")
                return f"Invalid or expired token: {e}", 403

            # Extract info
            grant_id = params.get("grant_id")
            action = params.get("action")
            thread = params.get("thread")
            grant_fullname = params.get("grant_fullname")
            space_id = params.get("space_id")
            requester = params.get("requester")
            entitlement = params.get("entitlement")
            duration = params.get("duration")
            justification = params.get("justification")
            requested_at = params.get("requested_at")
            l1_approver = params.get("l1_approver")
            l1_email = params.get("l1_email")
            l1_approved_at = params.get("l1_approved_at")
            l1_action = params.get("l1_action", "UNKNOWN")
            roles = params.get("roles", [])

            if not all([grant_id, action, thread, grant_fullname, space_id]):
                main_logger.error("Missing critical data")
                return "Missing critical data", 400

            main_logger.info(f"Processing L2 {action.upper()} for grant: {grant_id}")

            # Exchange code for token
            token_resp = requests.post(TOKEN_URL, data={
                "code": code,
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "redirect_uri": REDIRECT_URI,
                "grant_type": "authorization_code",
            })
            if token_resp.status_code != 200:
                return f"Failed to fetch token: {token_resp.text}", 500

            tokens = token_resp.json()

            # Validate ID token
            try:
                id_info = id_token.verify_oauth2_token(tokens["id_token"], google_requests.Request(), CLIENT_ID)
                user_email = id_info.get("email", "unknown")
                user_name = id_info.get("name", user_email)
            except Exception as e:
                return f"Invalid ID token: {str(e)}", 400

            # ===== SECURITY: User Authorization =====
            l2_config = load_l2_config()
            user_authorized = any(a["email"] == user_email for a in l2_config)

            local_tz = pytz.timezone("Asia/Jakarta")
            now_str = datetime.now(local_tz).strftime("%Y-%m-%d %H:%M:%S")

            if not user_authorized:
                main_logger.warning(f"Unauthorized L2 by {user_email}")
                msg = {
                    "thread": {"name": thread},
                    "text": f"Unauthorized L2 Action\nEmail `{user_email}` is not allowed to {action.upper()}.\n{now_str}"
                }
                send_chat_message(space_id, msg, reply_option=True)
                return auto_close_html(f"{user_email} does not have access")

            # ===== SECURITY: PAM API Validation =====
            main_logger.info("Validating with PAM API...")
            pam_get_url = f"https://privilegedaccessmanager.googleapis.com/v1/{grant_fullname}"
            pam_headers = {"Authorization": f"Bearer {tokens['access_token']}"}
            status_resp = requests.get(pam_get_url, headers=pam_headers)

            if status_resp.status_code != 200:
                main_logger.error(f"Failed to check grant: {status_resp.text}")
                return auto_close_html("Failed to check grant")

            grant_data = status_resp.json()
            current_status = grant_data.get("state", "").upper()
            grant_requester = grant_data.get("requester", "")

            # Validate requester matches
            if grant_requester != requester:
                main_logger.error(f"Requester mismatch! Expected: {requester}, Got: {grant_requester}")
                msg = {
                    "thread": {"name": thread},
                    "text": f"SECURITY ALERT\nRequester mismatch detected.\nGrant ID: `{grant_id}`"
                }
                send_chat_message(space_id, msg, reply_option=True)
                return auto_close_html("Requester mismatch")

            # Self-approval check
            if user_email == grant_requester and action == "approve":
                main_logger.warning(f"Self-approval attempt by {user_email}")
                msg = {
                    "thread": {"name": thread},
                    "text": f"Self-Approval Not Allowed\n`{user_email}` cannot approve their own request.\n{now_str}"
                }
                send_chat_message(space_id, msg, reply_option=True)
                return auto_close_html("Self-approval blocked")

            # Check processable
            if current_status not in ["APPROVAL_AWAITED", "APPROVAL_AWAITED_IN_FOREGROUND"]:
                main_logger.info(f"Grant already {current_status}")
                msg = {
                    "thread": {"name": thread},
                    "text": f"Already Processed\nGrant is already *{current_status}*.\n{now_str}"
                }
                send_chat_message(space_id, msg, reply_option=True)
                return auto_close_html(f"Already {current_status}")

            main_logger.info(f"All checks passed - {action}")

            # ===== Execute PAM Action =====
            pam_action_url = f"https://privilegedaccessmanager.googleapis.com/v1/{grant_fullname}:{action}"
            pam_response = requests.post(pam_action_url, headers={
                "Authorization": f"Bearer {tokens['access_token']}",
                "Content-Type": "application/json"
            }, json={})

            if pam_response.status_code == 403:
                main_logger.warning(f"Insufficient privileges for {user_email}")
                msg = {
                    "thread": {"name": thread},
                    "text": f"Insufficient Privileges\n`{user_email}` cannot {action.upper()}.\n{now_str}"
                }
                send_chat_message(space_id, msg, reply_option=True)
                return auto_close_html(f"Insufficient privileges")

            if pam_response.status_code != 200:
                main_logger.error(f"PAM API error: {pam_response.text}")
                return auto_close_html(f"PAM API error")

            # Build audit log
            audit_log = {
                "event_type": "pam_approval_workflow_completed",
                "grant_id": grant_id,
                "grant_fullname": grant_fullname,
                "final_action": action.upper(),
                "final_status": "APPROVED" if action == "approve" else "DENIED",
                "security_validation": {
                    "token_encryption": "Fernet (AES-128 + HMAC-SHA256)",
                    "token_expiry_validated": True,
                    "pam_api_cross_validated": True,
                    "requester_verified": True
                },
                "workflow_timeline": {
                    "request_initiated": {
                        "timestamp": requested_at,
                        "requester": requester,
                        "entitlement": entitlement,
                        "duration": duration,
                        "justification": justification,
                        "roles_requested": roles
                    },
                    "l1_action": {
                        "timestamp": l1_approved_at,
                        "approver_name": l1_approver,
                        "approver_email": l1_email,
                        "action": l1_action.upper()
                    },
                    "l2_final": {
                        "timestamp": now_str,
                        "approver_name": user_name,
                        "approver_email": user_email,
                        "action": action.upper()
                    }
                },
                "access_details": {
                    "entitlement_resource": entitlement,
                    "requested_duration": duration,
                    "granted_roles": roles if action == "approve" else []
                }
            }

            # Send to Coralogix
            coralogix_success = send_coralogix_log(audit_log)

            # Final message
            roles_display = ", ".join(roles[:3]) if roles else "None"
            if len(roles) > 3:
                roles_display += f" +{len(roles)-3} more"

            final_msg = {
                "thread": {"name": thread},
                "text": f"WORKFLOW COMPLETED\n\n{'GRANTED' if action == 'approve' else 'REJECTED'} by `{user_email}`\n\nSummary:\n- Grant: `{grant_id}`\n- L1: {l1_approver} ({l1_action.upper()})\n- L2: {user_name} ({action.upper()})\n- Roles: {roles_display}\nSecurity: All validated\n\n{now_str}\nAudit: {'Sent' if coralogix_success else 'Failed'}"
            }
            send_chat_message(space_id, final_msg, reply_option=True)

            main_logger.info("Completed successfully")
            return auto_close_html(f"{action.upper()} by {user_name}")

        except Exception as e:
            main_logger.error(f"Error: {e}")
            return f"System error: {str(e)}", 500

    else:
        # === Initiate OAuth ===
        path_parts = path.split('/')

        if len(path_parts) < 3:
            return "Invalid URL format", 400

        encrypted_token = path_parts[2]

        # Decrypt and validate
        try:
            main_logger.info(f"Decrypting token...")
            params = decrypt_token(encrypted_token, validate_expiry=True)

            token_age = validate_token_age(encrypted_token)
            main_logger.info(f"Valid. Age: {token_age.get('age_hours', 0):.2f}h")

        except ValueError as e:
            main_logger.error(f"Invalid token - {e}")
            return f"<html><body><h2>Invalid Token</h2><p>{e}</p></body></html>", 403

        grant_id = params.get("grant_id")
        action = params.get("action")

        main_logger.info(f"OAuth for grant: {grant_id}, action: {action}")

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

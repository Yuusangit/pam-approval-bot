# PAM Approval Bot

A Google Chat bot that sits in front of GCP's Privileged Access Manager (PAM) and handles approval routing, so requesters and approvers don't have to figure out who owns what across a bunch of GCP projects.

This is the code behind a writeup I published on Medium: "Building a Self-Service PAM Approval Bot on Google Chat." That post covers the reasoning and a security mistake I made along the way in more detail than this README does. This repo is the sanitized version of what's actually running.

## What it does

When someone requests time-bound access through PAM, the request has to clear two approval steps before it's granted:

1. **L1**, a first-pass approver determined automatically based on what kind of access is being requested. Could be a role-specific team (security, DBA, SRE), a requester's manager, or their squad lead.
2. **L2**, a small group of senior engineers who do the final review and are the only ones who can actually trigger the grant.

Both steps happen entirely inside Google Chat. The bot posts a card with the request details and Approve/Reject buttons, and clicking one takes the approver through a Google OAuth login before anything is recorded, so we know it was actually them.

<img width="1400" height="1050" alt="image" src="https://github.com/user-attachments/assets/e02121cb-e2f0-43f6-919e-b1dcca72103b" />


## How a request flows

A user requests access through PAM. PAM logs a `CreateGrant` event. A log sink in that project forwards it to Pub/Sub, which a central Cloud Run service picks up.

That service (`pam-request-initiator`) works out who L1 should be, based on a suffix on the entitlement name, and posts the request into a shared Chat space with the right person tagged.

If L1 approves, `pam-l1-handler` escalates to L2 with a new set of buttons. If L1 rejects, L2 still gets a say (a rejection-only button) so there's always a human checkpoint before anything is finalized.

Only when L2 approves does `pam-final-executor` actually call the PAM API, using the approving engineer's own OAuth token rather than a service account, so the audit trail on GCP's side reflects the real person.

## Repo layout

```
code/
  pam-request-initiator/   Cloud Run service, entry point from Pub/Sub, determines L1 and posts the first card
  pam-l1-handler/          Cloud Run service, handles the L1 OAuth callback and escalates to L2
  pam-final-executor/      Cloud Run service, handles the L2 OAuth callback and calls the PAM API
  L1.yaml                  Example L1 approver config (role based teams)
  L2.yaml                  Example L2 approver config
apps-script/
  appsscript.gs            Syncs a squad/member spreadsheet into Cloud Storage every 5 minutes
entitlement-terraform/
  pam-entitlements.tf      Example Terraform for the PAM entitlements themselves
  variable.tf, provider.tf, backend.tf

```

## Why buttons are encrypted tokens instead of plain links

Google Chat card buttons only support opening a URL. There's no signed "this button was clicked by user X" callback the way some other chat platforms offer, so the request details have to travel through the URL somehow.

The first version of this put that data directly into query parameters, which turned out to be a mistake: URL encoding isn't encryption, and anything in a URL tends to end up somewhere it shouldn't (request logs, OAuth redirect logs, browser history). The current version encrypts the whole payload with Fernet and puts a single opaque, expiring token in the URL path instead. Full details, including exactly how I found the leak, are in the Medium post.

## What was changed before publishing

This was pulled from a real internal system, so the following was sanitized throughout:

- The real company domain and any `@company.co.id`-style emails were replaced with `@example.com`.
- Real employee names were replaced with generic labels (`person1`, `person2`, ...).
- Google Chat user IDs (`users/...`) were replaced with randomized values.
- The GCP organization ID and Cloud Run project number were replaced with randomized placeholders (`XXXXXXXXXXXX` or random digits).
- The Google Chat space ID was replaced with a placeholder (`spaces/REPLACE_WITH_YOUR_SPACE_ID`).
- The company name prefix used in internal project/resource naming was replaced with `acme`.

## Running this yourself

This isn't a drop-in deployable package. It's the actual internal implementation with company-specific values swapped for placeholders, so you'll need to fill in your own values before any of it runs:

- A Fernet key for `pam-encryption-key`. Generate one with `Fernet.generate_key()`.
- An OAuth client ID and secret for `client-id-pam` and `client-secret-pam`, set up in your own Google Cloud project, with `redirect-url-l1` and `redirect-url-l2` pointing at your deployed Cloud Run URLs.
- Your own `L1.yaml` and `L2.yaml` with real approver emails and Chat user IDs.
- A Cloud Storage bucket with `squads.csv` and `members.csv` if you want squad-based routing, and your own copy of the Apps Script pointed at your bucket.
- A Coralogix key if you want the audit log shipped there, or you can swap `send_coralogix_log` for whatever logging destination you use. It fails safe either way; nothing else breaks if it's missing.
- A log sink and Pub/Sub topic in each source project, forwarding `CreateGrant` events from PAM's audit log to `pam-request-initiator`.

Each service directory has its own `requirements.txt`.

## A few things worth knowing before you build on this

This system assumes the underlying PAM entitlement's IAM approver group is broader than the L1/L2 lists here, on purpose, as a break-glass path if the bot itself is down. That means this workflow is an accountability and routing layer on top of PAM, not the actual security boundary. Keep that IAM group small.

There's no single-use enforcement on the approval links themselves. A valid token could technically be clicked twice. This is fine in practice because the final status check right before the PAM API call prevents a grant from being processed more than once, but it's worth knowing if you're adapting this for something with different guarantees.

Squad membership currently lives in two places (a CSV in Cloud Storage and the underlying IAM group), and nothing enforces that they stay in sync.

## License

Feel free to use it

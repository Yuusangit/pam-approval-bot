locals {
  acme-sre-admin     = ["group:sre-admin@example.com"]
  acme-sre-member    = ["group:sre-member-group@example.com"]
  acme-dev-group     = ["group:dev-group@example.com"]
  acme-tl-list       = ["group:tech-lead-group@example.com"]
  acme-it-prod       = ["group:production-bau@example.com", "group:production-widget@example.com"]
  acme-it-prod-group = ["group:it-production-group@example.com"]
  acme-rm            = ["group:rm-group@example.com"]
  acme-approval      = ["group:pam-approval@example.com"]
  acme-data-solution = ["group:data-solution-group@example.com"]
  acme-dev-finance   = ["group:dev-finance@example.com"]
  acme-dw-group      = ["group:dw-group@example.com"]
  acme-it-dba        = ["group:it-dba@example.com"]
  acme-dev-digi      = ["group:dev-digital@example.com"]
  acme-pmo           = ["group:pmo-group@example.com"]
  acme-task-allo     = ["group:taskallo-group@example.com"]
  acme-agency        = ["group:agency-group@example.com"]
  acme-bq-user       = ["group:big-query-user@example.com"]
  acme-fe-lead       = ["group:fe-lead-group@example.com"]
  acme-squad-fb       = ["group:squadfb@example.com"]
  acme-squad-db       = ["group:squaddb@example.com"]
  
}

# Security Team

module "entitlement_sre_sec" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-sre-sec"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-sre-member
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudkms.admin" },
    { role = "roles/cloudkms.cryptoKeyEncrypter" },
    { role = "roles/cloudkms.cryptoKeyEncrypterDecrypter" },
    { role = "roles/serviceusage.apiKeysAdmin" }, 
    { role = "roles/secretmanager.secretAccessor" },
    { role = "roles/securitycenter.adminViewer" }, 
    { role = "roles/resourcemanager.projectIamAdmin" },
    { role = "roles/iam.serviceAccountAdmin" },
    { role = "roles/iam.serviceAccountCreator" }, 
    { role = "roles/iam.serviceAccountKeyAdmin" },
    { role = "roles/dns.admin" },
    { role = "roles/compute.networkAdmin" },
    { role = "roles/bigquery.admin" },
    { role = "roles/iap.tunnelResourceAccessor" }
  ]
}

module "entitlement_techlead_sec" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-itprod-sec"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-tl-list
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudkms.viewer" },
    { role = "roles/cloudkms.cryptoKeyEncrypterDecrypter" }
  ]
}

module "entitlement_itprod_sec" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-itprod-sec"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-it-prod-group
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/iap.tunnelResourceAccessor" }
  ]
}

module "entitlement_rm_sec" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-rm-sec"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-rm
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/iap.tunnelResourceAccessor" }
  ]
}

module "entitlement_pmo_sec" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-pmo-sec"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-pmo
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/iap.tunnelResourceAccessor" }
  ]
}

# Tech Lead

module "entitlement_bquser_tld" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-bquser-tld"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-bq-user
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/bigquery.dataViewer" },
    { role = "roles/bigquery.jobUser"}
  ]
}

module "entitlement_techlead_tld" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-techlead-tld"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-tl-list
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/bigquery.dataViewer" },
    { role = "roles/bigquery.jobUser"},
    {
      role = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
    },
    {
      role = "roles/bigquery.studioUser"
    },
    { 
      role = "roles/cloudkms.viewer"
    },
    {
      role = "roles/firebase.admin"
    }
  ]
}

module "entitlement_itpord_tld" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-itprod-tld"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-it-prod-group
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/bigquery.dataViewer" },
    { role = "roles/bigquery.jobUser"}
  ]
}

module "entitlement_qa_tld" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-qa-tld"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-it-prod-group
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/bigquery.dataViewer" }
  ]
}

module "entitlement_agency_tld" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-agency-tld"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-agency
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/firebase.growthAdmin" },
    { role = "roles/firebase.qualityAdmin"},
    { role = "roles/firebase.viewer"}
  ]
}

module "entitlement_felead_tld" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-felead-tld"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-fe-lead
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/firebase.growthAdmin" },
    { role = "roles/firebase.qualityAdmin"},
    { role = "roles/firebase.viewer"}
  ]
}

# DBA Lead

module "entitlement_itprod_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-itprod-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-it-prod-group
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.studioUser" }
  ]
}

module "entitlement_techlead_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-techlead-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-tl-list
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.studioUser" }
  ]
}

module "entitlement_devfinance_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-devfinance-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-dev-finance
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.studioUser" }
  ]
}

module "entitlement_itdba_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-itdba-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-it-dba
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.studioUser" },
    { role = "organizations/430980500978/roles/sqlbackuprestore" }
  ]
}

module "entitlement_dw_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-datawerehouse-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-dw-group
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.studioUser" }
  ]
}

module "entitlement_ds_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-datasolution-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-data-solution
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.studioUser" }
  ]
}

module "entitlement_rm_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-rm-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-rm
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.studioUser" }
  ]
}

module "entitlement_devdigital_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-devdigital-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-dev-digi
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.studioUser" }
  ]
}

module "entitlement_sre_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-sre-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-sre-member
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.admin" }
  ]
}

# SRE Lead

module "entitlement_itdba_sre" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-itdba-sre"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-it-dba
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "organizations/430980500978/roles/sqlbackuprestore" }
  ]
}

module "entitlement_itprod_sre" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-itprod-sre"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-it-prod-group
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/compute.instanceAdmin.v1" },
    { role = "roles/compute.osLogin" },
    { role = "roles/logging.admin" },
    { role = "roles/container.developer"}
  ]
}

module "entitlement_rm_sre" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-rm-sre"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-rm
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/compute.osLogin" }
  ]
}

module "entitlement_sre_sre" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-sre-sre"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-sre-member
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/storage.objectAdmin" },
    { role = "roles/compute.admin" },
    { role = "roles/compute.instanceAdmin.v1" },
    { role = "roles/compute.osLogin" },
    { role = "roles/container.admin" },
    { role = "roles/container.clusterAdmin" },
    { role = "roles/logging.admin" },
    { role = "roles/serviceusage.serviceUsageConsumer" },
    { role = "roles/storage.admin" },
    { role = "roles/firebase.admin" },
    { role = "roles/firebasestorage.admin" },
    { role = "roles/cloudsupport.techSupportEditor" },
    { role = "roles/storagetransfer.admin"},
    { role = "roles/gkebackup.admin"},
    { role = "roles/redis.admin"}

  ]
}

# Squad

module "entitlement_squadfb_tld" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-squadfb-saa"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-squad-fb
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/firebase.growthAdmin" },
    { role = "roles/firebase.qualityAdmin"},
    { role = "roles/firebase.viewer"},
    { role = "roles/bigquery.dataViewer"},
    { role = "roles/bigquery.studioUser"},
    { role = "roles/bigquery.jobUser"}
  ]
}

module "entitlement_squaddb_dba" {
  source  = "GoogleCloudPlatform/pam/google"
  version = "~> 3.0"

  entitlement_id                  = "access-squaddb-dba"
  parent_id                       = lookup(var.project_id, terraform.workspace)
  parent_type                     = "project"
  grant_service_agent_permissions = false
  max_request_duration_hours      = 8
  require_approver_justification  = false

  organization_id = lookup(var.organization_id, terraform.workspace)

  entitlement_requesters = local.acme-squad-db
  entitlement_approvers  = local.acme-approval
  role_bindings = [
    { role = "roles/cloudsql.studioUser" },
    { role = "roles/cloudsql.viewer" }
  ]
}
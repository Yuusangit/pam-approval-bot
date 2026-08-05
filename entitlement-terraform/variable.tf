variable "project_id" {
  description = "The ID of the project in which to create the resources."
  type        = map(string)
  default = {
    devops        = "acme-devsecops"
    bau-nonprod   = "acme-internal-app-nonprod"
    bau-prod      = "acme-internal-app-production"
    bravo-nonprod = "widget-project-nonprod"
    bravo-prod    = "widget-project-482910"
    orgz          = "430980500978"
    acme-ku        = "acme-id"
    core-prod     = "core-system-prod"
    ocr-prod      = "acme-document-ocr-production"
    dash-billing  = "acme-dashboard-billing-prod"
  }
}

variable "organization_id" {
  description = "The ID of the organization in which to create the resources."
  type        = map(string)
  default = {
    devops        = "acme-devsecops"
    bau-nonprod   = "acme-internal-app-nonprod"
    bau-prod      = "acme-internal-app-production"
    bravo-nonprod = "widget-project-nonprod"
    bravo-prod    = "widget-project-482910"
    orgz          = "acme.co.id"
    acme-ku        = "acme-id"
    core-prod     = "core-system-prod"
    ocr-prod      = "acme-document-ocr-production"
    dash-billing  = "acme-dashboard-billing-prod"
  }
}


variable "region" {
  description = "region in which to deploy"
  type        = map(string)
  default = {
    devops        = "asia-southeast2"
    bau-nonprod   = "asia-southeast2"
    bau-prod      = "asia-southeast2"
    bravo-nonprod = "asia-southeast2"
    bravo-prod    = "asia-southeast2"
    orgz          = "asia-southeast2"
    acme-ku        = "asia-southeast2"
    core-prod     = "asia-southeast2"
    ocr-prod      = "asia-southeast2"
    dash-billing  = "asia-southeast2"
  }
}


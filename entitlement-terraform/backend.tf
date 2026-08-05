terraform {
  backend "gcs" {
    bucket = "gcp-devsecops-terraform-state"
    prefix = "gcp-product/pam-v2"
  }
}

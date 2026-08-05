provider "google" {
  region = lookup(var.region, terraform.workspace)
}

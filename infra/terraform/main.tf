terraform {
  required_version = ">= 1.10, < 2.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "6.50.0"
    }
  }
}
provider "google" {
  project = var.project_id
  region  = var.region
}
variable "project_id" {
  type = string
  validation {
    condition     = can(regex("^hotel-revenue-[a-z0-9-]{2,15}$", var.project_id))
    error_message = "Use a new dedicated hotel-revenue project ID."
  }
}
variable "billing_account" {
  type      = string
  sensitive = true
  validation {
    condition     = can(regex("^[0-9A-Z]{6}-[0-9A-Z]{6}-[0-9A-Z]{6}$", var.billing_account))
    error_message = "Use the verified personal billing account's ID."
  }
}
variable "region" {
  type    = string
  default = "us-central1"
}
variable "zone" {
  type    = string
  default = "us-central1-a"
}

resource "google_project" "hotel" {
  project_id          = var.project_id
  name                = "Hotel Revenue Intelligence"
  billing_account     = var.billing_account
  auto_create_network = false
  deletion_policy     = "PREVENT"
}
resource "google_project_service" "enabled" {
  for_each = toset([
    "serviceusage.googleapis.com", "cloudresourcemanager.googleapis.com", "iam.googleapis.com",
    "compute.googleapis.com", "iap.googleapis.com", "oslogin.googleapis.com", "storage.googleapis.com",
    "bigquery.googleapis.com", "aiplatform.googleapis.com",
  ])
  project            = google_project.hotel.project_id
  service            = each.value
  disable_on_destroy = false
}
resource "google_compute_network" "workbench" {
  project                 = google_project.hotel.project_id
  name                    = "hotel-workbench"
  auto_create_subnetworks = false
  depends_on              = [google_project_service.enabled]
}
resource "google_compute_subnetwork" "workbench" {
  project                  = google_project.hotel.project_id
  region                   = var.region
  name                     = "workbench-private"
  network                  = google_compute_network.workbench.id
  ip_cidr_range            = "10.72.0.0/24"
  private_ip_google_access = true
}
resource "google_compute_firewall" "https" {
  project       = google_project.hotel.project_id
  name          = "workbench-https"
  network       = google_compute_network.workbench.name
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["hotel-workbench"]
  allow {
    protocol = "tcp"
    ports    = ["443"]
  }
}
resource "google_compute_firewall" "iap" {
  project       = google_project.hotel.project_id
  name          = "workbench-iap-ssh"
  network       = google_compute_network.workbench.name
  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["hotel-workbench"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}
resource "google_service_account" "runtime" {
  project      = google_project.hotel.project_id
  account_id   = "hotel-workbench"
  display_name = "Hotel Workbench runtime"
  depends_on   = [google_project_service.enabled]
}
resource "google_project_iam_custom_role" "vertex_inference" {
  project     = google_project.hotel.project_id
  role_id     = "hotelVertexGenerate"
  title       = "Hotel Vertex prediction"
  permissions = ["aiplatform.endpoints.predict"]
  depends_on  = [google_project_service.enabled]
}
resource "google_project_iam_member" "vertex" {
  project = google_project.hotel.project_id
  role    = google_project_iam_custom_role.vertex_inference.name
  member  = google_service_account.runtime.member
}
resource "google_project_iam_member" "warehouse_jobs" {
  project = google_project.hotel.project_id
  role    = "roles/bigquery.jobUser"
  member  = google_service_account.runtime.member
}
resource "google_storage_bucket" "artifacts" {
  project                     = google_project.hotel.project_id
  name                        = "${var.project_id}-artifacts"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  soft_delete_policy {
    retention_duration_seconds = 0
  }
  lifecycle_rule {
    action { type = "Delete" }
    condition { age = 30 }
  }
  depends_on = [google_project_service.enabled]
}
resource "google_storage_bucket_iam_member" "artifact_reader" {
  bucket = google_storage_bucket.artifacts.name
  role   = "roles/storage.objectViewer"
  member = google_service_account.runtime.member
}
resource "google_bigquery_dataset" "analytics" {
  project                     = google_project.hotel.project_id
  dataset_id                  = "hotel_analytics"
  location                    = var.region
  default_table_expiration_ms = 1209600000
  delete_contents_on_destroy  = false
  depends_on                  = [google_project_service.enabled]
}
resource "google_bigquery_dataset_iam_member" "analytics_writer" {
  project    = google_project.hotel.project_id
  dataset_id = google_bigquery_dataset.analytics.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = google_service_account.runtime.member
}
resource "google_compute_address" "https" {
  project      = google_project.hotel.project_id
  region       = var.region
  name         = "workbench-https"
  address_type = "EXTERNAL"
  depends_on   = [google_project_service.enabled]
}
resource "google_compute_instance" "workbench" {
  project        = google_project.hotel.project_id
  zone           = var.zone
  name           = "hotel-workbench"
  machine_type   = "e2-standard-2"
  desired_status = "TERMINATED"
  tags           = ["hotel-workbench"]
  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
      size  = 40
      type  = "pd-standard"
    }
  }
  network_interface {
    subnetwork = google_compute_subnetwork.workbench.id
    access_config { nat_ip = google_compute_address.https.address }
  }
  metadata = {
    enable-oslogin         = "TRUE"
    block-project-ssh-keys = "TRUE"
  }
  shielded_instance_config {
    enable_secure_boot          = true
    enable_vtpm                 = true
    enable_integrity_monitoring = true
  }
  service_account {
    email  = google_service_account.runtime.email
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }
}
output "project_id" { value = google_project.hotel.project_id }
output "artifact_bucket" { value = google_storage_bucket.artifacts.name }
output "public_address" { value = google_compute_address.https.address }
output "warehouse" { value = google_bigquery_dataset.analytics.dataset_id }
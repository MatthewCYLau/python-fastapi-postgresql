resource "google_secret_manager_secret" "db_password" {
  project   = var.project
  secret_id = "python-fastapi-${local.db_name_suffix}-db-password"

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "accessor" {
  project   = var.project
  secret_id = google_secret_manager_secret.db_password.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cloud_sql_instance_user.email}"
}

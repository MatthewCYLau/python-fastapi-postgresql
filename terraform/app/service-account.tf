resource "google_service_account" "cloud_sql_instance_user" {
  account_id   = "fastapi-db-iam-user"
  display_name = "fast-api-db-iam-user"
}

/*
resource "google_project_iam_member" "cloud_sql_instance_user" {
  project = var.project
  role    = "roles/cloudsql.instanceUser"
  member  = "serviceAccount:${google_service_account.cloud_sql_instance_user.email}"
  condition {
    title       = "resource_name_equals_cloud_sql_instance_name"
    description = "Resource name equals ${google_sql_database_instance.this.name}"
    expression  = "resource.name == 'projects/${var.project}/instances/${google_sql_database_instance.this.name}'"
  }
}


resource "google_project_iam_member" "cloud_sql_instance_user_client" {
  project = var.project
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.cloud_sql_instance_user.email}"
  condition {
    title       = "resource_name_equals_cloud_sql_instance_name"
    description = "Resource name equals ${google_sql_database_instance.this.name}"
    expression  = "resource.name == 'projects/${var.project}/instances/${google_sql_database_instance.this.name}'"
  }
}
*/

resource "google_project_iam_custom_role" "app_sql_user" {
  role_id     = "appSqlUser"
  title       = "Application Cloud SQL user"
  description = "Custom role for application Cloud SQL database operations"
  permissions = [
    "cloudsql.instances.get",
    "cloudsql.instances.connect",
    "cloudsql.instances.executeSql",
    "cloudsql.instances.login",
  ]
}

resource "google_project_iam_member" "app_cloud_sql_user" {
  project = var.project
  role    = google_project_iam_custom_role.app_sql_user.name
  member  = "serviceAccount:${google_service_account.cloud_sql_instance_user.email}"
  condition {
    title       = "resource_name_equals_cloud_sql_instance_name"
    description = "Resource name equals ${google_sql_database_instance.this.name}"
    expression  = "resource.name == 'projects/${var.project}/instances/${google_sql_database_instance.this.name}'"
  }
}

resource "google_project_iam_member" "app_cloud_sql_user_read_replica" {
  project = var.project
  role    = google_project_iam_custom_role.app_sql_user.name
  member  = "serviceAccount:${google_service_account.cloud_sql_instance_user.email}"
  condition {
    title       = "resource_name_equals_cloud_sql_instance_name"
    description = "Resource name equals ${google_sql_database_instance.replica.name}"
    expression  = "resource.name == 'projects/${var.project}/instances/${google_sql_database_instance.replica.name}'"
  }
}

resource "google_secret_manager_secret_iam_member" "jwt_secret_access" {
  secret_id = "projects/${data.google_project.project.number}/secrets/jwt-secret"
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cloud_sql_instance_user.email}"
}

resource "google_secret_manager_secret_iam_member" "github_token_secret_access" {
  secret_id = "projects/${data.google_project.project.number}/secrets/github-token"
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cloud_sql_instance_user.email}"
}

resource "google_project_iam_member" "app_storage_bucket_creator" {
  project = var.project
  role    = google_project_iam_custom_role.storage_bucket_creator.name
  member  = "serviceAccount:${google_service_account.cloud_sql_instance_user.email}"
}

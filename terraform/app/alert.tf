resource "google_monitoring_notification_channel" "email" {
  display_name = "Database Admin Email"
  type         = "email"
  labels = {
    email_address = "lau.cy.matthew@gmail.com"
  }
}

resource "google_monitoring_alert_policy" "cloud_sql_high_cpu" {
  display_name = "Cloud SQL High CPU Utilization (> 80%)"
  combiner     = "OR"
  conditions {
    display_name = "Cloud SQL CPU utilization - 80% threshold"

    condition_threshold {
      filter          = "resource.type = \"cloudsql_database\" AND metric.type = \"cloudsql.googleapis.com/database/cpu/utilization\" AND resource.label.database_id = \"${google_sql_database_instance.this.project}:${google_sql_database_instance.this.name}\""
      duration        = "300s" # Evaluated over a 5-minute window
      comparison      = "COMPARISON_GT"
      threshold_value = 0.8 # 80%

      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MEAN"
      }
    }
  }

  notification_channels = [
    google_monitoring_notification_channel.email.name,
  ]

  alert_strategy {
    auto_close = "1800s" # Automatically close incident after 30 mins if CPU drops
  }
}

resource "google_monitoring_alert_policy" "cloud_sql_high_disk" {
  display_name = "Cloud SQL High Disk Utilization (> 85%)"
  combiner     = "OR"
  conditions {
    display_name = "Cloud SQL Disk utilization - 85% threshold"

    condition_threshold {
      filter          = "resource.type = \"cloudsql_database\" AND metric.type = \"cloudsql.googleapis.com/database/disk/utilization\" AND resource.label.database_id = \"${google_sql_database_instance.this.project}:${google_sql_database_instance.this.name}\""
      duration        = "300s"
      comparison      = "COMPARISON_GT"
      threshold_value = 0.85 # 85%

      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MEAN"
      }
    }
  }

  notification_channels = [
    google_monitoring_notification_channel.email.name,
  ]

  alert_strategy {
    auto_close = "1800s"
  }
}

resource "google_monitoring_alert_policy" "cloud_sql_high_connections" {
  display_name = "Cloud SQL High Connection Count"
  combiner     = "OR"
  conditions {
    display_name = "Cloud SQL PostgreSQL Backends - High Connection Count"

    condition_threshold {
      // Adjust threshold_value based on your instance's max_connections limit
      filter          = "resource.type = \"cloudsql_database\" AND metric.type = \"cloudsql.googleapis.com/database/postgresql/num_backends\" AND resource.label.database_id = \"${google_sql_database_instance.this.project}:${google_sql_database_instance.this.name}\""
      duration        = "300s"
      comparison      = "COMPARISON_GT"
      threshold_value = 70 # Adjust based on your max_connections limit (e.g., 70 connections)

      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MEAN"
      }
    }
  }

  notification_channels = [
    google_monitoring_notification_channel.email.name,
  ]

  alert_strategy {
    auto_close = "1800s"
  }
}

resource "google_monitoring_alert_policy" "cloud_sql_uptime" {
  display_name = "Cloud SQL Instance Down"
  combiner     = "OR"
  conditions {
    display_name = "Cloud SQL Instance uptime health check"

    condition_threshold {
      filter          = "resource.type = \"cloudsql_database\" AND metric.type = \"cloudsql.googleapis.com/database/up\" AND resource.label.database_id = \"${google_sql_database_instance.this.project}:${google_sql_database_instance.this.name}\""
      duration        = "60s"
      comparison      = "COMPARISON_LT"
      threshold_value = 1

      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_NEXT_OLDER"
      }
    }
  }

  notification_channels = [
    google_monitoring_notification_channel.email.name,
  ]

  alert_strategy {
    auto_close = "1800s" # Increased to meet the 30-minute minimum API requirement
  }
}

resource "google_logging_metric" "cloud_run_error_count" {
  name        = "cloudrun-${var.cloud_run_service_name}-error-count"
  description = "Counts ERROR or higher severity logs for Cloud Run service ${var.cloud_run_service_name}"

  filter = <<-EOT
    resource.type="cloud_run_revision"
    resource.labels.service_name="${var.cloud_run_service_name}"
    severity>=ERROR
  EOT

  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
    unit        = "1"
  }
}

resource "google_monitoring_alert_policy" "cloud_run_error_alert" {
  display_name = "Cloud Run Error Rate High: ${var.cloud_run_service_name}"
  combiner     = "OR"

  conditions {
    display_name = "Error count > 5 in 5m"

    condition_threshold {
      filter          = "metric.type=\"logging.googleapis.com/user/${google_logging_metric.cloud_run_error_count.name}\" resource.type=\"cloud_run_revision\""
      duration        = "300s"
      comparison      = "COMPARISON_GT"
      threshold_value = 5

      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_SUM"
        cross_series_reducer = "REDUCE_SUM"
        group_by_fields      = ["resource.label.service_name"]
      }

      trigger {
        count = 10
      }
    }
  }

  notification_channels = [
    google_monitoring_notification_channel.email.name
  ]

  alert_strategy {
    auto_close = "1800s"
  }
}

resource "google_logging_metric" "cloud_run_unauthorized_count" {
  name        = "cloudrun-${var.cloud_run_service_name}-unauthorized-count"
  description = "Counts HTTP 401 responses for Cloud Run service ${var.cloud_run_service_name}"

  filter = <<-EOT
    resource.type="cloud_run_revision"
    resource.labels.service_name="${var.cloud_run_service_name}"
    httpRequest.status=401
  EOT

  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
    unit        = "1"
  }
}

resource "google_monitoring_alert_policy" "cloud_run_unauthorized_alert" {
  display_name = "Cloud Run Unauthorized Responses High: ${var.cloud_run_service_name}"
  combiner     = "OR"

  conditions {
    display_name = "401 responses > 10 in 5m"

    condition_threshold {
      filter          = "metric.type=\"logging.googleapis.com/user/${google_logging_metric.cloud_run_unauthorized_count.name}\" resource.type=\"cloud_run_revision\""
      duration        = "0s"
      comparison      = "COMPARISON_GT"
      threshold_value = 10

      aggregations {
        alignment_period     = "300s"
        per_series_aligner   = "ALIGN_SUM"
        cross_series_reducer = "REDUCE_SUM"
        group_by_fields      = ["resource.label.service_name"]
      }

      trigger {
        count = 1
      }
    }
  }

  notification_channels = [
    google_monitoring_notification_channel.email.name
  ]

  alert_strategy {
    auto_close = "1800s"
  }
}

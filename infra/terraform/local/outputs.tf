output "cluster_name" {
  value = module.eks.name
}

output "ecr_repositories" {
  value = { for name, repo in aws_ecr_repository.service : name => repo.repository_url }
}

output "environments" {
  description = "Per environment: bus, queues and tables (the values the kustomize overlays use)."
  value = {
    for env, m in module.environment : env => {
      bus    = m.bus_name
      queues = m.queue_names
      tables = m.table_names
    }
  }
}

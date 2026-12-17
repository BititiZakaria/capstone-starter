output "bucket_id" {
  description = "Nom / ID du bucket S3 provisionne"
  value       = aws_s3_bucket.models.id
}

output "bucket_arn" {
  description = "ARN du bucket S3"
  value       = aws_s3_bucket.models.arn
}

output "iam_policy_arn" {
  description = "ARN de la politique IAM en lecture seule"
  value       = aws_iam_policy.read_models.arn
}

output "iam_policy_document" {
  description = "Contenu JSON de la politique IAM generee"
  value       = aws_iam_policy.read_models.policy
}

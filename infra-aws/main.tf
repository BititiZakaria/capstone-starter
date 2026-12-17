resource "aws_s3_bucket" "models" {
  bucket = var.bucket_name

  tags = {
    Name    = var.bucket_name
    Purpose = "ml-models-storage"
  }
}

resource "aws_s3_bucket_public_access_block" "models" {
  bucket = aws_s3_bucket.models.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Politique IAM de moindre privilege : lecture seule restreinte au prefixe var.allowed_prefix (Exercice 2)
resource "aws_iam_policy" "read_models" {
  name        = "read-models"
  description = "Lecture seule sur le prefixe ${var.allowed_prefix} du bucket ${aws_s3_bucket.models.bucket}"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "AllowListModelsPrefix"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = aws_s3_bucket.models.arn
        Condition = {
          StringLike = {
            "s3:prefix" = ["${var.allowed_prefix}*"]
          }
        }
      },
      {
        Sid      = "AllowReadModelsObjects"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.models.arn}/${var.allowed_prefix}*"
      }
    ]
  })
}

# Bucket S3 privado para logos de tienda (cifrado KMS, acceso público bloqueado)
# y distribución CloudFront con Origin Access Control (OAC) hacia el bucket.
# El binario del logo no pasa por la Lambda: se sube por URL prefirmada.

resource "aws_s3_bucket" "logos" {
  bucket = "${var.name_prefix}-logos"
  tags   = merge(var.tags, { Unit = "u1-tenants" })
}

resource "aws_s3_bucket_public_access_block" "logos" {
  bucket                  = aws_s3_bucket.logos.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logos" {
  bucket = aws_s3_bucket.logos.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.kms_key_arn
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_versioning" "logos" {
  bucket = aws_s3_bucket.logos.id
  versioning_configuration {
    status = "Enabled"
  }
}

# Política del bucket: solo CloudFront (vía OAC) puede leer los objetos; sin
# acceso público directo a S3. Se crea solo si se provee el id del OAC compartido.
data "aws_iam_policy_document" "logos_bucket" {
  count = var.cloudfront_logo_oac_id != "" ? 1 : 0

  statement {
    sid     = "AllowCloudFrontServicePrincipalReadOnly"
    effect  = "Allow"
    actions = ["s3:GetObject"]

    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }

    resources = ["${aws_s3_bucket.logos.arn}/*"]
  }
}

resource "aws_s3_bucket_policy" "logos" {
  count  = var.cloudfront_logo_oac_id != "" ? 1 : 0
  bucket = aws_s3_bucket.logos.id
  policy = data.aws_iam_policy_document.logos_bucket[0].json
}

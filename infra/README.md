# AWS Image And Production Setup

## Required Backend Settings

Set these as environment variables in the backend task/service, not in the frontend bundle:

```text
AWS_REGION=ap-south-1
S3_BUCKET_NAME=<private-image-bucket>
S3_UPLOAD_URL_TTL_SECONDS=300
S3_DOWNLOAD_URL_TTL_SECONDS=900
S3_MAX_IMAGE_SIZE_BYTES=5242880
S3_MAX_IMAGE_PIXELS=40000000
DATABASE_URL=postgresql+psycopg://<user>:<password>@<rds-endpoint>:5432/<database>?sslmode=require
FRONTEND_ORIGIN=https://store.example.com
SESSION_COOKIE_SECURE=true
```

The app accepts AWS region IDs such as `ap-south-1`. A display label may end with the ID, but the ID form is recommended. Do not put AWS credentials in the frontend, source control, or production `.env` files. Use the backend runtime's IAM task/instance role. Grant only `s3:PutObject`, `s3:GetObject`, and `s3:DeleteObject` on `arn:aws:s3:::<private-image-bucket>/*`.

Keep the bucket private and enable S3 Block Public Access. The presigned PUT binds the exact `Content-Type` and `Content-Length`; the API then compares S3 metadata with the saved upload intent and decodes the bytes with Pillow before promoting the object to `products/`. Product rows store only the confirmed S3 key. The API returns a fresh short-lived signed image URL by redirecting through `/api/v1/products/{id}/image`.

## Bucket CORS And Lifecycle

Replace `https://store.example.com` in `s3-cors.json` with the exact deployed frontend origin. Remove localhost origins for production if they are no longer needed. Apply both configs with AWS CLI:

```powershell
aws s3api put-bucket-cors --bucket $env:S3_BUCKET_NAME --cors-configuration file://infra/s3-cors.json
aws s3api put-bucket-lifecycle-configuration --bucket $env:S3_BUCKET_NAME --lifecycle-configuration file://infra/s3-lifecycle.json
$env:AWS_REGION = 'ap-south-1'
$env:FRONTEND_ORIGIN = 'https://store.example.com'
python scripts/check_s3_cors.py
```

The CORS check uses the local AWS credential chain and confirms the configured origin allows browser PUT uploads and GET image reads. S3 lifecycle removes abandoned pending uploads after one day; confirmed images are copied into `products/` and are not covered by that expiry rule.

## Database And EC2 Deployment

The repository's `compose.production.yaml` uses the existing RDS instance and S3 bucket; it does not define a database container or create AWS resources. Follow [DEPLOYMENT.md](../DEPLOYMENT.md) for the EC2 setup, TLS, manual migration, and verification commands.

Allow inbound RDS PostgreSQL `5432` only from the EC2 security group. Keep the RDS instance private, enable backups and encryption, and use the supplied endpoint/database. Set `DATABASE_URL` with `sslmode=verify-full` and the AWS RDS CA bundle. Production startup does not run Alembic migrations.

Attach an EC2 instance profile with only `s3:PutObject`, `s3:GetObject`, and `s3:DeleteObject` on `arn:aws:s3:::ecommerce-product-img123/*`. Do not put AWS access keys in environment files. Keep the bucket private and enable S3 Block Public Access.

The production CORS template is `s3-cors.production.json`. Replace its example origin with the exact HTTPS storefront origin before applying it. The existing `s3-cors.json` retains localhost origins for local development; do not apply that broader configuration to production. Apply the lifecycle rule only if abandoned uploads should expire under `product-uploads/`.

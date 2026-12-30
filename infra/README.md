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

## Database And Deploy Order

1. Create PostgreSQL RDS in private subnets; allow inbound `5432` only from the backend service security group. Enable backups and encryption.
2. Create the private S3 bucket and attach the restricted policy to the backend runtime role.
3. Set production secrets through Secrets Manager or the target platform's secret store. Set `FRONTEND_ORIGIN` to the exact browser origin and use HTTPS so secure session cookies work.
4. Apply the CORS and lifecycle configuration above.
5. Run the new Alembic migration once against RDS before deploying the new backend image. From the project root, use the repository's Alembic-safe invocation because the local `alembic/` directory shadows `python -m alembic`:

```powershell
python -c "import sys; sys.path.remove(''); from alembic.config import main; sys.path.insert(0, '.'); main()" upgrade head
```

6. Build and deploy the backend using the root `Dockerfile`. Build the frontend using `frontend/Dockerfile.production` with `VITE_API_BASE_URL=https://api.example.com`. Put TLS and DNS in front of both services, then verify `/api/health`, registration/admin product operations, upload confirmation, and browser upload from the production origin.

7. Schedule `python scripts/cleanup_product_images.py` as a periodic backend task (for example, once daily). It removes expired upload-intent records and drains `product_image_cleanup`; failed S3 deletes stay queued for the next run. The S3 lifecycle rule separately expires abandoned objects under `product-uploads/`.

The repository contains build and configuration artifacts, but no AWS account, RDS endpoint, deployment target, DNS name, or IAM role was provided; therefore, no cloud resources have been provisioned and no production deployment has been run. A target such as ECS/Fargate or App Runner and its network/domain details are still needed to generate or execute target-specific infrastructure.

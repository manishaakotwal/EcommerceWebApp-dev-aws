# EC2 production deployment

This deploys the existing FastAPI and React application on the supplied EC2 instance (`13.232.229.120`) with Docker Compose and Nginx. It uses the existing RDS endpoint/database and S3 bucket; it does not create a database, migrate automatically, or delete database data.

## Before deploying

1. Point a DNS `A` record for your storefront hostname to `13.232.229.120`. A trusted HTTPS certificate requires a hostname; the IP address alone is not enough for production session cookies.
2. In the EC2 security group, allow inbound TCP `80` and `443` from the intended clients and restrict SSH to administrator addresses. Do not expose port `8000`.
3. In the RDS security group, allow inbound TCP `5432` only from the EC2 security group. Confirm EC2 can resolve and reach `ecommerce-postgres.c38sggowgya3.ap-south-1.rds.amazonaws.com`.
4. Attach an EC2 instance profile with this object-scoped policy for `ecommerce-product-img123`:

   ```json
   {
     "Version": "2012-10-17",
     "Statement": [{
       "Effect": "Allow",
       "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
       "Resource": "arn:aws:s3:::ecommerce-product-img123/*"
     }]
   }
   ```

   The bucket should remain private with S3 Block Public Access enabled. The application uses the EC2 role through the AWS SDK credential chain; do not add access keys to `.env.production`. Require IMDSv2 on the instance; Docker bridge networking may require an instance metadata response hop limit of `2` for the container to retrieve role credentials.
5. Install Docker Engine and the Docker Compose plugin on the EC2 host. Verify `docker compose version`. Clone or copy this repository to the host. The package commands below assume Ubuntu; use the equivalent packages for other EC2 operating systems.

## Configure secrets and TLS

Run from the project directory on EC2:

```bash
cp .env.production.example .env.production
chmod 600 .env.production
mkdir -p certs/nginx
curl -fsSLo certs/rds-global-bundle.pem https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem
```

Edit `.env.production` and replace the example `DOMAIN_NAME` and storefront origin; `FRONTEND_ORIGIN` must be `https://` plus `DOMAIN_NAME`. Set `DATABASE_URL` to the existing RDS endpoint and `ecommerce_db`; URL-encode special characters in the database password. Keep `sslmode=verify-full` and the configured RDS CA path. Set `ADMIN_EMAILS` to the trusted administrator email address(es), or leave it empty to disable admin access. Google OAuth is optional; configure all OAuth settings together and register the exact HTTPS callback URL if enabling it.

Install Certbot (`sudo apt-get update && sudo apt-get install -y certbot` on Ubuntu). Obtain a trusted certificate for the storefront hostname with its standalone HTTP challenge while port 80 is not in use, then copy the certificate and private key:

```bash
sudo certbot certonly --standalone -d store.example.com
sudo install -m 0644 /etc/letsencrypt/live/store.example.com/fullchain.pem certs/nginx/fullchain.pem
sudo install -m 0640 /etc/letsencrypt/live/store.example.com/privkey.pem certs/nginx/privkey.pem
```

Replace `store.example.com` with the hostname in `.env.production`. The certificate files are ignored by Git and mounted read-only into Nginx. Plan certificate renewal: standalone renewal needs port 80 to be available, and renewed files must be copied into `certs/nginx` before restarting the frontend container.

## Configure S3 browser uploads

Replace `https://store.example.com` in `infra/s3-cors.production.json` with the exact `FRONTEND_ORIGIN` from `.env.production`, then apply the production-only CORS file:

```bash
aws s3api put-bucket-cors \
  --bucket ecommerce-product-img123 \
  --region ap-south-1 \
  --cors-configuration file://infra/s3-cors.production.json
```

The existing `infra/s3-cors.json` includes localhost origins for local development; do not apply it to the production bucket. The app's IAM role needs no bucket listing permission. The existing lifecycle rule only expires abandoned objects under `product-uploads/`, not product images.

## Review, migrate, and start

Back up the existing database and review the Alembic revisions before any schema change. Migrations are intentionally not run by Compose or container startup. If a migration is needed and approved, run it manually as a separate, explicit operation:

```bash
docker compose --env-file .env.production -f compose.production.yaml build api
docker compose --env-file .env.production -f compose.production.yaml run --rm api \
  python -c "import sys; sys.path.remove(''); from alembic.config import main; sys.path.insert(0, '.'); main()" upgrade head
```

If no migration is needed, omit the migration command. Then validate configuration, build, and start:

```bash
docker compose --env-file .env.production -f compose.production.yaml config
docker compose --env-file .env.production -f compose.production.yaml build
docker compose --env-file .env.production -f compose.production.yaml up -d
docker compose --env-file .env.production -f compose.production.yaml ps
docker compose --env-file .env.production -f compose.production.yaml logs --tail=100 api frontend
```

Nginx serves the built React app over HTTPS and proxies `/api` to FastAPI on the private Compose network. The API port is not published to the host. The production frontend uses same-origin API paths; local Vite development retains its existing API default.

## Verify

```bash
curl -fsS https://store.example.com/api/health
curl -I https://store.example.com/
```

Also verify registration/sign-in and sign-out, admin-only product actions, product image upload/confirmation, and S3-backed image display in a browser. Confirm the session cookie has `Secure`, `HttpOnly`, and `SameSite=Lax` attributes. Production CORS only allows the configured storefront origin; local development retains its localhost origins.

The supplied EC2 IP alone does not provide DNS, TLS certificates, RDS credentials/network access, or an IAM instance profile. Those must be configured in AWS before this Compose stack can serve production traffic.

import os
import sys
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import dotenv_values


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    environment = {
        **dotenv_values(project_root / ".env"),
        **os.environ,
    }
    bucket = environment.get("S3_BUCKET_NAME")
    region = environment.get("AWS_REGION", "ap-south-1")
    frontend_origin = environment.get("FRONTEND_ORIGIN", "http://localhost:5173")
    if not bucket:
        raise SystemExit("S3_BUCKET_NAME must be set")

    try:
        rules = boto3.client("s3", region_name=region).get_bucket_cors(Bucket=bucket)[
            "CORSRules"
        ]
    except (BotoCoreError, ClientError) as exc:
        raise SystemExit(
            f"Could not read bucket CORS configuration ({type(exc).__name__})"
        ) from exc

    for rule in rules:
        origins = set(rule.get("AllowedOrigins", []))
        methods = set(rule.get("AllowedMethods", []))
        headers = set(rule.get("AllowedHeaders", []))
        if (
            frontend_origin in origins
            and {"PUT", "GET"}.issubset(methods)
            and ("*" in headers or "content-type" in {header.lower() for header in headers})
        ):
            print(f"S3 CORS allows image upload and retrieval from {frontend_origin}")
            return 0

    raise SystemExit(
        f"S3 CORS is missing origin {frontend_origin} with PUT/GET and Content-Type headers"
    )


if __name__ == "__main__":
    sys.exit(main())

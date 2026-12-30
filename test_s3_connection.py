
import boto3
from botocore.exceptions import ClientError, BotoCoreError

AWS_REGION = "ap-south-1"
AWS_PROFILE = "ecommerce-dev"
BUCKET_NAME = "ecommerce-product-img123"


def test_s3_connection():
    try:
        # Create AWS session
        session = boto3.Session(
            profile_name=AWS_PROFILE,
            region_name=AWS_REGION
        )

        # Create S3 client
        s3_client = session.client("s3")

        # Check bucket access
        response = s3_client.head_bucket(
            Bucket=BUCKET_NAME
        )

        print("S3 connection successful!")
        print("Bucket:", BUCKET_NAME)
        print(
            "HTTP Status:",
            response["ResponseMetadata"]["HTTPStatusCode"]
        )

        # Check bucket region
        location = s3_client.get_bucket_location(
            Bucket=BUCKET_NAME
        )

        print(
            "Bucket region:",
            location["LocationConstraint"]
        )

    except (ClientError, BotoCoreError) as error:
        print("S3 connection failed!")
        print(error)


if __name__ == "__main__":
    test_s3_connection()

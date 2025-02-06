import pulumi
import pulumi_aws as aws
import pulumi_random as random

config = pulumi.Config("s3")

CELERY_RESULT_BUCKET_NAME = config.get("celery_result_bucket_name") or "celery-results"
KEYS_BUCKET_NAME = config.get("keys_bucket_name") or "keys"

# Generate a random suffix for the bucket name
random_suffix = random.RandomString(
    "celery-results-bucket-suffix",
    length=6,
    special=False,
    upper=False
)

celery_results_bucket = aws.s3.Bucket(
    "celery-results-bucket",
    bucket=random_suffix.result.apply(lambda suffix: f"{CELERY_RESULT_BUCKET_NAME}-{suffix}"),
    versioning={
        "enabled": True  # Enable versioning
    }
)

keys_bucket = aws.s3.Bucket(
    "keys-bucket",
    bucket=random_suffix.result.apply(lambda suffix: f"{KEYS_BUCKET_NAME}-{suffix}")
)

# Export the bucket name
pulumi.export("s3.celery_result_bucket", celery_results_bucket.bucket)

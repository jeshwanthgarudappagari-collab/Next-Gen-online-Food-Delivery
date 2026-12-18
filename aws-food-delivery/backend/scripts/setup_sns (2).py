"""Idempotent AWS SNS topic provisioning and subscription helper."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import boto3
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TOPIC_SUFFIXES = {
    "SNS_TOPIC_ARN": "order-events",
    "SNS_CUSTOMER_TOPIC_ARN": "customer-alerts",
    "SNS_RESTAURANT_TOPIC_ARN": "restaurant-alerts",
    "SNS_DELIVERY_TOPIC_ARN": "delivery-alerts",
}


def provision_sns_topics(
    *,
    region_name: str,
    prefix: str = "cloudbite",
    endpoint_url: str | None = None,
    email_subscriber: str | None = None,
) -> dict[str, str]:
    """Create CloudBite SNS topics idempotently and return env-var to ARN map."""
    kwargs = {"region_name": region_name}
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
    sns = boto3.client("sns", **kwargs)

    arns: dict[str, str] = {}
    for env_key, suffix in TOPIC_SUFFIXES.items():
        topic_name = f"{prefix}-{suffix}"
        res = sns.create_topic(
            Name=topic_name,
            Tags=[
                {"Key": "Project", "Value": "CloudBite"},
                {"Key": "ManagedBy", "Value": "setup_sns.py"},
            ],
        )
        topic_arn = res["TopicArn"]
        arns[env_key] = topic_arn

        if email_subscriber:
            sns.subscribe(
                TopicArn=topic_arn,
                Protocol="email",
                Endpoint=email_subscriber.strip(),
            )

    return arns


def main() -> int:
    load_dotenv(BACKEND_DIR / ".env")

    parser = argparse.ArgumentParser(
        description="Provision CloudBite AWS SNS notification topics."
    )
    parser.add_argument(
        "--region",
        default=os.environ.get("AWS_REGION", "us-east-1"),
        help="AWS region (default: AWS_REGION or us-east-1)",
    )
    parser.add_argument(
        "--prefix",
        default=os.environ.get("SNS_TOPIC_PREFIX", "cloudbite"),
        help="SNS topic prefix (default: cloudbite)",
    )
    parser.add_argument(
        "--endpoint-url",
        default=os.environ.get("SNS_ENDPOINT_URL") or None,
        help="Optional custom SNS endpoint URL",
    )
    parser.add_argument(
        "--email",
        default=None,
        help="Optional email address to subscribe to all provisioned topics",
    )
    args = parser.parse_args()

    arns = provision_sns_topics(
        region_name=args.region,
        prefix=args.prefix,
        endpoint_url=args.endpoint_url,
        email_subscriber=args.email,
    )
    print("# Add these values to your .env configuration:")
    for env_key, arn in arns.items():
        print(f"{env_key}={arn}")
    if args.email:
        print(
            f"# Check {args.email} inbox and confirm AWS SNS subscription links."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

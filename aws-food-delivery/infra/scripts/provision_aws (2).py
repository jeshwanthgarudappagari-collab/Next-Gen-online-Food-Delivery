"""Provision CloudBite AWS infrastructure (IAM Role, Instance Profile, DynamoDB, SNS, SSM Secret)."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
IAM_DIR = ROOT_DIR / "infra" / "iam"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.storage.dynamodb_store import DynamoDBStore  # noqa: E402
from scripts.setup_sns import provision_sns_topics  # noqa: E402


def _render_policy(template_name: str, region: str, account_id: str) -> str:
    raw = (IAM_DIR / template_name).read_text(encoding="utf-8")
    return raw.replace("${AWS_REGION}", region).replace("${AWS_ACCOUNT_ID}", account_id)


def ensure_iam_instance_profile(
    *,
    region: str,
    account_id: str,
    role_name: str = "CloudBiteEC2Role",
    profile_name: str = "CloudBiteEC2InstanceProfile",
) -> str:
    """Create least-privilege IAM Role and EC2 Instance Profile idempotently."""
    iam = boto3.client("iam", region_name=region)
    trust_policy = (IAM_DIR / "ec2-trust-policy.json").read_text(encoding="utf-8")

    try:
        iam.get_role(RoleName=role_name)
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "NoSuchEntity":
            raise
        iam.create_role(
            RoleName=role_name,
            AssumeRolePolicyDocument=trust_policy,
            Description="Least-privilege EC2 runtime role for CloudBite (DynamoDB, SNS, SSM)",
        )

    inline_policies = {
        "CloudBiteDynamoDBPolicy": "cloudbite-dynamodb-policy.json",
        "CloudBiteSNSPolicy": "cloudbite-sns-policy.json",
        "CloudBiteSSMPolicy": "cloudbite-ssm-policy.json",
    }
    for policy_name, file_name in inline_policies.items():
        iam.put_role_policy(
            RoleName=role_name,
            PolicyName=policy_name,
            PolicyDocument=_render_policy(file_name, region, account_id),
        )

    try:
        profile_res = iam.get_instance_profile(InstanceProfileName=profile_name)
        profile_arn = profile_res["InstanceProfile"]["Arn"]
        attached_roles = [
            r["RoleName"] for r in profile_res["InstanceProfile"].get("Roles", [])
        ]
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "NoSuchEntity":
            raise
        profile_res = iam.create_instance_profile(InstanceProfileName=profile_name)
        profile_arn = profile_res["InstanceProfile"]["Arn"]
        attached_roles = []

    if role_name not in attached_roles:
        iam.add_role_to_instance_profile(
            InstanceProfileName=profile_name, RoleName=role_name
        )

    return profile_arn


def ensure_ssm_secret(
    *, region: str, param_name: str = "/cloudbite/prod/secret-key"
) -> None:
    """Create a secure JWT signing key in SSM Parameter Store if missing."""
    ssm = boto3.client("ssm", region_name=region)
    try:
        ssm.get_parameter(Name=param_name, WithDecryption=False)
        print(f"SSM Parameter '{param_name}' already exists.")
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ParameterNotFound":
            raise
        ssm.put_parameter(
            Name=param_name,
            Value=secrets.token_urlsafe(48),
            Type="SecureString",
            Description="CloudBite JWT signing key",
        )
        print(f"Created SecureString SSM Parameter '{param_name}'.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Provision CloudBite AWS IAM, DynamoDB, SNS, and SSM resources."
    )
    parser.add_argument(
        "--region",
        default=os.environ.get("AWS_REGION", "us-east-1"),
        help="Target AWS region (default: us-east-1)",
    )
    parser.add_argument(
        "--prefix",
        default="cloudbite",
        help="Resource name prefix for DynamoDB tables and SNS topics",
    )
    parser.add_argument(
        "--email",
        default=None,
        help="Optional email address to subscribe to SNS order topics",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print rendered IAM policies and provisioning plan without calling AWS",
    )
    args = parser.parse_args()

    if args.dry_run:
        plan = {
            "region": args.region,
            "prefix": args.prefix,
            "iam_role": "CloudBiteEC2Role",
            "instance_profile": "CloudBiteEC2InstanceProfile",
            "dynamodb_tables": [
                f"{args.prefix}-users",
                f"{args.prefix}-restaurants",
                f"{args.prefix}-orders",
                f"{args.prefix}-notifications",
            ],
            "sns_topics": [
                f"{args.prefix}-order-events",
                f"{args.prefix}-customer-alerts",
                f"{args.prefix}-restaurant-alerts",
                f"{args.prefix}-delivery-alerts",
            ],
            "ssm_parameter": "/cloudbite/prod/secret-key",
        }
        print(json.dumps(plan, indent=2))
        return 0

    sts = boto3.client("sts", region_name=args.region)
    account_id = sts.get_caller_identity()["Account"]

    profile_arn = ensure_iam_instance_profile(
        region=args.region, account_id=account_id
    )
    print(f"IAM Instance Profile ready: {profile_arn}")

    store = DynamoDBStore(
        region_name=args.region,
        table_prefix=args.prefix,
        auto_create=False,
        seed_on_empty=False,
    )
    created_tables = store.ensure_tables_exist()
    seed_counts = store.seed_demo_data()
    print(f"DynamoDB tables created: {created_tables or 'already existed'}")
    print(f"DynamoDB seed summary: {seed_counts}")

    sns_arns = provision_sns_topics(
        region_name=args.region,
        prefix=args.prefix,
        email_subscriber=args.email,
    )
    ensure_ssm_secret(region=args.region)

    print("\n# Production .env values:")
    print("FLASK_ENV=production")
    print("STORAGE_BACKEND=dynamodb")
    print("NOTIFIER_BACKEND=sns")
    print(f"AWS_REGION={args.region}")
    print(f"DYNAMODB_TABLE_PREFIX={args.prefix}")
    print("SSM_SECRET_KEY_PARAM=/cloudbite/prod/secret-key")
    for k, v in sns_arns.items():
        print(f"{k}={v}")

    print("\n# Sample EC2 Launch Command (IMDSv2 required + IAM Instance Profile):")
    print(
        f"aws ec2 run-instances --region {args.region} "
        "--image-id <AL2023_AMI_ID> --instance-type t3.small "
        "--iam-instance-profile Name=CloudBiteEC2InstanceProfile "
        "--metadata-options HttpTokens=required,HttpEndpoint=enabled "
        "--security-group-ids <SG_HTTP_SSH_ID> --key-name <KEY_PAIR> "
        "--user-data file://infra/ec2/user-data.sh"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

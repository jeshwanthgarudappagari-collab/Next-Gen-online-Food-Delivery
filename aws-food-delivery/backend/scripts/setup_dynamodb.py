"""Idempotent Amazon DynamoDB table provisioning and demo seeding script."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.storage.dynamodb_store import DynamoDBStore  # noqa: E402


def main() -> int:
    load_dotenv(BACKEND_DIR / ".env")

    parser = argparse.ArgumentParser(
        description="Provision CloudBite DynamoDB tables and GSIs."
    )
    parser.add_argument(
        "--region",
        default=os.environ.get("AWS_REGION", "us-east-1"),
        help="AWS region (default: AWS_REGION or us-east-1)",
    )
    parser.add_argument(
        "--prefix",
        default=os.environ.get("DYNAMODB_TABLE_PREFIX", "cloudbite"),
        help="DynamoDB table name prefix (default: cloudbite)",
    )
    parser.add_argument(
        "--endpoint-url",
        default=os.environ.get("DYNAMODB_ENDPOINT_URL") or None,
        help="Optional custom DynamoDB endpoint (e.g. http://localhost:8000)",
    )
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Seed demo users, restaurants, and sample orders if tables are empty",
    )
    args = parser.parse_args()

    store = DynamoDBStore(
        region_name=args.region,
        endpoint_url=args.endpoint_url,
        table_prefix=args.prefix,
        auto_create=False,
        seed_on_empty=False,
    )

    created = store.ensure_tables_exist()
    if created:
        print(f"Created DynamoDB tables: {', '.join(created)}")
    else:
        print(f"All DynamoDB tables with prefix '{args.prefix}' already exist.")

    if args.seed:
        counts = store.seed_demo_data()
        print(f"Seed summary: {counts}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

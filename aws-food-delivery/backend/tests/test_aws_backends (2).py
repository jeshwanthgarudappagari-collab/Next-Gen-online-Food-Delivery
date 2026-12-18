import json
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

from app import create_app
from app.routes.orders import can_user_view_order
from app.storage.dynamodb_store import DynamoDBStore
from scripts.setup_sns import provision_sns_topics

ROOT_DIR = Path(__file__).resolve().parents[2]
IAM_DIR = ROOT_DIR / "infra" / "iam"


def _login(client, email: str, password: str = "Demo@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.get_json()["token"]


@mock_aws
def test_dynamodb_and_sns_full_order_lifecycle():
    region = "us-east-1"

    # Provision SNS topics + SQS verification queue subscribed to delivery alerts
    arns = provision_sns_topics(region_name=region, prefix="cloudbite-test")
    sqs = boto3.client("sqs", region_name=region)
    sns = boto3.client("sns", region_name=region)

    queue_url = sqs.create_queue(QueueName="delivery-verify-q")["QueueUrl"]
    queue_arn = sqs.get_queue_attributes(
        QueueUrl=queue_url, AttributeNames=["QueueArn"]
    )["Attributes"]["QueueArn"]
    sns.subscribe(
        TopicArn=arns["SNS_DELIVERY_TOPIC_ARN"],
        Protocol="sqs",
        Endpoint=queue_arn,
        Attributes={"RawMessageDelivery": "false"},
    )

    # Boot Flask app configured with DynamoDB + SNS backends
    app = create_app(
        "testing",
        test_config={
            "STORAGE_BACKEND": "dynamodb",
            "NOTIFIER_BACKEND": "sns",
            "AWS_REGION": region,
            "DYNAMODB_TABLE_PREFIX": "cloudbite-test",
            "DYNAMODB_AUTO_CREATE": True,
            "DYNAMODB_SEED_ON_EMPTY": True,
            "SNS_TOPIC_ARN": arns["SNS_TOPIC_ARN"],
            "SNS_CUSTOMER_TOPIC_ARN": arns["SNS_CUSTOMER_TOPIC_ARN"],
            "SNS_RESTAURANT_TOPIC_ARN": arns["SNS_RESTAURANT_TOPIC_ARN"],
            "SNS_DELIVERY_TOPIC_ARN": arns["SNS_DELIVERY_TOPIC_ARN"],
        },
    )

    with app.test_client() as client:
        health = client.get("/api/health").get_json()
        assert health["storage_backend"] == "dynamodb"
        assert health["notifier_backend"] == "sns"
        assert health["realtime_sync"] == "sse"

        customer_token = _login(client, "customer@example.com")
        restaurant_token = _login(client, "restaurant@example.com")
        rider_token = _login(client, "rider@example.com")

        # Register a second delivery rider to test atomic claim conflict
        rider2_res = client.post(
            "/api/auth/register",
            json={
                "name": "Kabir Mehta",
                "email": "rider2@example.com",
                "password": "Password@123",
                "role": "delivery",
            },
        )
        assert rider2_res.status_code == 201
        rider2_token = rider2_res.get_json()["token"]

        # Customer places an order (stored in DynamoDB with Decimal conversion)
        order_res = client.post(
            "/api/orders",
            headers={"Authorization": f"Bearer {customer_token}"},
            json={
                "restaurant_id": "rest-1",
                "delivery_address": "42 Indiranagar 12th Main",
                "items": [{"item_id": "item-101", "quantity": 2}],
            },
        )
        assert order_res.status_code == 201
        order = order_res.get_json()["order"]
        order_id = order["order_id"]
        assert order["total_amount"] == 498.0
        assert order["delivery_partner_id"] is None

        # Restaurant moves order to READY_FOR_PICKUP (publishes to SNS delivery topic)
        for status in ("CONFIRMED", "PREPARING", "READY_FOR_PICKUP"):
            res = client.patch(
                f"/api/orders/{order_id}/status",
                headers={"Authorization": f"Bearer {restaurant_token}"},
                json={"status": status},
            )
            assert res.status_code == 200
            assert res.get_json()["order"]["status"] == status

        # Rider 1 claims atomically; Rider 2 must get 409 conflict
        claim1 = client.post(
            f"/api/delivery/{order_id}/claim",
            headers={"Authorization": f"Bearer {rider_token}"},
        )
        assert claim1.status_code == 200
        assert claim1.get_json()["order"]["delivery_partner_name"] == "Rohan Verma"

        claim2 = client.post(
            f"/api/delivery/{order_id}/claim",
            headers={"Authorization": f"Bearer {rider2_token}"},
        )
        assert claim2.status_code == 409

        # Rider 1 updates note and completes delivery
        note_res = client.patch(
            f"/api/delivery/{order_id}/location",
            headers={"Authorization": f"Bearer {rider_token}"},
            json={"tracking_note": "2 mins away from Residency Road"},
        )
        assert note_res.status_code == 200
        assert (
            note_res.get_json()["order"]["tracking_note"]
            == "2 mins away from Residency Road"
        )

        for status in ("PICKED_UP", "OUT_FOR_DELIVERY", "DELIVERED"):
            res = client.patch(
                f"/api/orders/{order_id}/status",
                headers={"Authorization": f"Bearer {rider_token}"},
                json={"status": status},
            )
            assert res.status_code == 200

        # Verify notification audit trail recorded aws-sns channel & message ID
        notif_res = client.get(
            "/api/orders/notifications",
            headers={"Authorization": f"Bearer {customer_token}"},
        )
        assert notif_res.status_code == 200
        notifs = notif_res.get_json()["notifications"]
        sns_notifs = [n for n in notifs if n.get("order_id") == order_id]
        assert len(sns_notifs) >= 4
        assert all(n["channel"] == "aws-sns" for n in sns_notifs)
        assert all(n.get("sns_message_id") for n in sns_notifs)

    # Verify SNS actually delivered the READY_FOR_PICKUP alert into SQS
    msgs = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10).get(
        "Messages", []
    )
    assert len(msgs) >= 1
    envelope = json.loads(msgs[-1]["Body"])
    assert envelope["MessageAttributes"]["order_id"]["Value"] == order_id
    assert envelope["MessageAttributes"]["recipient_role"]["Value"] == "delivery"
    assert envelope["MessageAttributes"]["event_type"]["Value"] == "ORDER_READY_FOR_PICKUP"


@mock_aws
def test_dynamodb_ensure_tables_and_seed_idempotency():
    store = DynamoDBStore(
        region_name="us-east-1",
        table_prefix="cloudbite-idempotent",
        auto_create=False,
        seed_on_empty=False,
    )
    created_first = store.ensure_tables_exist()
    assert len(created_first) == 4
    created_second = store.ensure_tables_exist()
    assert created_second == []

    first_seed = store.seed_demo_data()
    assert first_seed["users"] == 3
    assert first_seed["restaurants"] == 3
    second_seed = store.seed_demo_data()
    assert second_seed == {"users": 0, "restaurants": 0, "orders": 0, "notifications": 0}


@mock_aws
def test_production_secret_enforcement_and_ssm_loading():
    # Refuses insecure default SECRET_KEY in production
    with pytest.raises(RuntimeError, match="Production startup blocked"):
        create_app(
            "production",
            test_config={
                "STORAGE_BACKEND": "local",
                "NOTIFIER_BACKEND": "local",
                "LOCAL_DB_PATH": None,
                "SECRET_KEY": "dev-secret-key-change-in-production",
                "SSM_SECRET_KEY_PARAM": "",
                "ALLOW_INSECURE_SECRET": False,
            },
        )

    # Loads JWT signing key from SSM Parameter Store when configured
    ssm = boto3.client("ssm", region_name="us-east-1")
    ssm.put_parameter(
        Name="/cloudbite/prod/secret-key",
        Value="super-strong-ssm-secret-value-for-production",
        Type="SecureString",
    )
    prod_app = create_app(
        "production",
        test_config={
            "STORAGE_BACKEND": "local",
            "NOTIFIER_BACKEND": "local",
            "LOCAL_DB_PATH": None,
            "AWS_REGION": "us-east-1",
            "SECRET_KEY": "dev-secret-key-change-in-production",
            "SSM_SECRET_KEY_PARAM": "/cloudbite/prod/secret-key",
        },
    )
    assert prod_app.config["SECRET_KEY"] == "super-strong-ssm-secret-value-for-production"


def test_sse_stream_auth_and_role_scoping():
    app = create_app("testing")
    with app.test_client() as client:
        unauth = client.get("/api/orders/stream")
        assert unauth.status_code == 401

    # Verify strict role-based visibility rules for real-time event filtering
    order = {
        "order_id": "ord-1",
        "customer_id": "cust-1",
        "restaurant_id": "rest-1",
        "delivery_partner_id": None,
        "status": "READY_FOR_PICKUP",
    }
    assert can_user_view_order({"user_id": "cust-1", "role": "customer"}, order) is True
    assert can_user_view_order({"user_id": "cust-2", "role": "customer"}, order) is False
    assert (
        can_user_view_order(
            {"user_id": "r1", "role": "restaurant", "restaurant_id": "rest-1"}, order
        )
        is True
    )
    assert can_user_view_order({"user_id": "rider-1", "role": "delivery"}, order) is True

    claimed_order = {**order, "delivery_partner_id": "rider-1"}
    assert (
        can_user_view_order({"user_id": "rider-2", "role": "delivery"}, claimed_order)
        is False
    )


def test_iam_policies_are_valid_and_least_privilege():
    policy_files = [
        "ec2-trust-policy.json",
        "cloudbite-dynamodb-policy.json",
        "cloudbite-sns-policy.json",
        "cloudbite-ssm-policy.json",
    ]
    for name in policy_files:
        doc = json.loads((IAM_DIR / name).read_text(encoding="utf-8"))
        assert doc["Version"] == "2012-10-17"
        assert len(doc["Statement"]) >= 1
        for stmt in doc["Statement"]:
            assert stmt["Effect"] == "Allow"
            resources = stmt.get("Resource", [])
            if isinstance(resources, str):
                resources = [resources]
            for res in resources:
                assert res != "*", f"Wildcard '*' resource found in {name}"

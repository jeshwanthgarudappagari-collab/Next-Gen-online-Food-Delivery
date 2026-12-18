from __future__ import annotations

import json
import logging
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)


class SNSNotifier:
    """AWS SNS notification dispatcher with role-based topic routing and store audit logging."""

    def __init__(
        self,
        store,
        *,
        region_name: str = "us-east-1",
        endpoint_url: str | None = None,
        topic_arn: str = "",
        role_topic_arns: dict[str, str] | None = None,
    ):
        self._store = store
        self._default_topic_arn = (topic_arn or "").strip()
        self._role_topic_arns = {
            k: (v or "").strip() for k, v in (role_topic_arns or {}).items()
        }

        client_kwargs: dict[str, Any] = {"region_name": region_name}
        if endpoint_url:
            client_kwargs["endpoint_url"] = endpoint_url

        # Uses boto3 default credential chain (EC2 IAM Role / IMDSv2 in production)
        self._sns = boto3.client("sns", **client_kwargs)

    def resolve_topic_arn(self, recipient_role: str) -> str:
        """Select role-specific SNS topic ARN if configured, else default topic ARN."""
        return self._role_topic_arns.get(recipient_role) or self._default_topic_arn

    def _build_sns_payload(
        self, order: dict, event_type: str, recipient_role: str, message: str
    ) -> str:
        email_body = (
            f"CloudBite Order Alert ({event_type})\n"
            f"----------------------------------------\n"
            f"Order ID:       {order['order_id']}\n"
            f"Restaurant:     {order.get('restaurant_name', '')}\n"
            f"Customer:       {order.get('customer_name', '')}\n"
            f"Status:         {order.get('status', '')}\n"
            f"Total Amount:   INR {order.get('total_amount', 0):.2f}\n"
            f"Tracking Note:  {order.get('tracking_note', '')}\n"
            f"Target Role:    {recipient_role}\n\n"
            f"{message}\n"
        )
        sms_body = f"CloudBite [{order['order_id']}]: {message}"[:140]
        return json.dumps(
            {
                "default": message,
                "email": email_body,
                "sms": sms_body,
            }
        )

    def notify_order_event(
        self, order: dict, event_type: str, recipient_role: str, message: str
    ) -> dict:
        topic_arn = self.resolve_topic_arn(recipient_role)
        channel = "aws-sns"
        sns_message_id = None
        sns_error = None

        if not topic_arn:
            channel = "aws-sns-unconfigured"
            logger.warning(
                "SNS topic ARN not configured for role '%s'; skipping SNS publish for %s",
                recipient_role,
                order["order_id"],
            )
        else:
            subject = f"[CloudBite] {event_type} - {order['order_id']}"[:100]
            try:
                response = self._sns.publish(
                    TopicArn=topic_arn,
                    Subject=subject,
                    Message=self._build_sns_payload(
                        order, event_type, recipient_role, message
                    ),
                    MessageStructure="json",
                    MessageAttributes={
                        "event_type": {
                            "DataType": "String",
                            "StringValue": event_type,
                        },
                        "recipient_role": {
                            "DataType": "String",
                            "StringValue": recipient_role,
                        },
                        "order_id": {
                            "DataType": "String",
                            "StringValue": order["order_id"],
                        },
                        "status": {
                            "DataType": "String",
                            "StringValue": str(order.get("status", "")),
                        },
                    },
                )
                sns_message_id = response.get("MessageId")
            except (ClientError, BotoCoreError) as exc:
                channel = "aws-sns-error"
                sns_error = str(exc)
                logger.exception(
                    "Failed to publish SNS notification for order %s", order["order_id"]
                )

        record = {
            "order_id": order["order_id"],
            "event_type": event_type,
            "recipient_role": recipient_role,
            "message": message,
            "channel": channel,
        }
        if topic_arn:
            record["topic_arn"] = topic_arn
        if sns_message_id:
            record["sns_message_id"] = sns_message_id
        if sns_error:
            record["error"] = sns_error

        return self._store.add_notification(record)

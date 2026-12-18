# CloudBite — Cloud-Native AWS Food Delivery Platform

A scalable, role-based food ordering and delivery platform built with **Flask** (Application Factory + Blueprints + SSE), **React + Tailwind CSS**, **Amazon DynamoDB**, **AWS SNS**, **least-privilege IAM policies**, and **EC2 + Gunicorn + Nginx** hosting.

## Architecture Overview

- **Multi-Role RBAC & JWT Auth (`backend/app/auth.py`)**: Strict separation of `customer`, `restaurant`, and `delivery` operational controls, with PBKDF2 password hashing and production JWT secret enforcement (supporting AWS SSM Parameter Store).
- **Fault-Tolerant Cloud Storage (`backend/app/storage/dynamodb_store.py`)**:
  - Four `PAY_PER_REQUEST` DynamoDB tables (`cloudbite-users`, `cloudbite-restaurants`, `cloudbite-orders`, `cloudbite-notifications`) with GSIs (`email-index`, `customer-orders-index`, `restaurant-orders-index`, `delivery-orders-index`, `status-orders-index`, `feed-created-index`) to eliminate table scans under peak traffic.
  - Atomic conditional writes (`ConditionExpression`) prevent two delivery riders from double-claiming the same `READY_FOR_PICKUP` order.
- **Automated Notification Loop (`backend/app/notifications/sns_notifier.py`)**:
  - Role-routed AWS SNS publishing (`SNS_CUSTOMER_TOPIC_ARN`, `SNS_RESTAURANT_TOPIC_ARN`, `SNS_DELIVERY_TOPIC_ARN`, or fallback `SNS_TOPIC_ARN`) with structured `default` / `email` / `sms` payloads and `MessageAttributes` (`event_type`, `recipient_role`, `order_id`, `status`).
- **Real-Time Order Synchronization (`backend/app/events.py`, `/api/orders/stream`)**:
  - Role-scoped Server-Sent Events (SSE) stream paired with a fallback poll so customer tracking, kitchen queues, and rider pickup pools synchronize immediately.
- **Zero Static AWS Credentials (`infra/iam/`)**:
  - Least-privilege IAM Role (`CloudBiteEC2Role`) and EC2 Instance Profile (`CloudBiteEC2InstanceProfile`) with IMDSv2 enforced (`HttpTokens=required`), so `boto3` obtains short-lived rotating credentials automatically with zero hardcoded keys.

## Milestone Status

- [x] **Milestone 1:** Web Application Development and UI Setup
- [x] **Milestone 2:** DynamoDB Database Creation and Setup (`dynamodb_store.py`, `backend/scripts/setup_dynamodb.py`)
- [x] **Milestone 3:** SNS Notification Setup & Real-Time SSE Sync (`sns_notifier.py`, `backend/scripts/setup_sns.py`, `events.py`)
- [x] **Milestone 4:** IAM Role Setup and EC2 Instance Configuration (`infra/iam/*.json`, `infra/scripts/provision_aws.py`, `infra/ec2/user-data.sh`)
- [x] **Milestone 5:** Deployment Using EC2 (`infra/ec2/cloudbite.service`, `infra/ec2/nginx-cloudbite.conf`, `infra/ec2/deploy.sh`)
- [x] **Milestone 6:** Testing and Verification (`backend/tests/test_api.py`, `backend/tests/test_aws_backends.py`)

## Project Structure

```text
aws-food-delivery/
├── backend/
│   ├── app/
│   │   ├── __init__.py                  # Flask factory + SSM secret loader + SSE bus
│   │   ├── config.py                    # Local / Testing / Production AWS configs
│   │   ├── auth.py                      # JWT auth & role-based access decorator
│   │   ├── events.py                    # Thread-safe OrderEventBus for SSE
│   │   ├── storage/
│   │   │   ├── seed_data.py             # Shared demo seed dataset
│   │   │   ├── local_store.py           # Local JSON/in-memory repository
│   │   │   └── dynamodb_store.py        # Amazon DynamoDB repository + GSIs + atomic claim
│   │   ├── notifications/
│   │   │   ├── local_notifier.py        # Local notification logger
│   │   │   └── sns_notifier.py          # AWS SNS role-routed publisher
│   │   └── routes/                      # health, auth, restaurants, orders (+SSE), delivery
│   ├── scripts/
│   │   ├── setup_dynamodb.py            # Idempotent DynamoDB table & GSI setup + seeding
│   │   └── setup_sns.py                 # Idempotent SNS topic creation & subscriptions
│   ├── tests/
│   │   ├── test_api.py                  # Core API & RBAC lifecycle tests
│   │   └── test_aws_backends.py         # Moto DynamoDB, SNS->SQS, SSM, SSE & IAM tests
│   ├── .env.example
│   ├── .env.production.example
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── api/client.js
│       ├── context/AuthContext.jsx
│       ├── hooks/useOrderStream.js      # Real-time SSE hook with fallback polling
│       ├── components/                  # Navbar, StatusBadge, OrderTimeline
│       └── pages/                       # AuthPage & Customer/Restaurant/Delivery dashboards
└── infra/
    ├── iam/                             # Least-privilege EC2 trust, DynamoDB, SNS & SSM policies
    ├── ec2/                             # systemd, Nginx (SSE-ready), user-data & deploy.sh
    └── scripts/provision_aws.py         # End-to-end AWS provisioning helper (--dry-run supported)
```

## Quick Start (Local Mode)

### 1. Backend (Flask API)
```powershell
cd backend
.\.venv\Scripts\python.exe run.py
```
API runs at `http://127.0.0.1:5000`.

Run the full backend test suite (including `moto`-simulated DynamoDB, SNS, and SSM):
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 2. Frontend (React + Tailwind CSS)
```powershell
cd frontend
npm run dev
```
UI runs at `http://localhost:5173` (with `/api` proxied to Flask on port `5000`).

### Demo Credentials (Password: `Demo@123`)
- **Customer:** `customer@example.com`
- **Restaurant Partner:** `restaurant@example.com`
- **Delivery Partner:** `rider@example.com`

## AWS Provisioning & EC2 Deployment

1. **Provision IAM Role, DynamoDB Tables, SNS Topics, and SSM Secret** (requires AWS CLI/SDK credentials with admin setup permissions):
   ```bash
   python infra/scripts/provision_aws.py --region us-east-1 --email alerts@example.com
   ```
   Use `--dry-run` first to preview the provisioning plan.

2. **Launch EC2 Instance (Amazon Linux 2023)** with the `CloudBiteEC2InstanceProfile`, IMDSv2 enforced (`HttpTokens=required`), and `infra/ec2/user-data.sh`.

3. **Configure `/opt/cloudbite/backend/.env`** from `backend/.env.production.example` (no AWS access keys needed; `boto3` uses the attached EC2 IAM Role).

4. **Deploy / Update Application**:
   ```bash
   sudo bash /opt/cloudbite/infra/ec2/deploy.sh
   ```

# Sri Anandha Jewelers — Complete Project & AWS Cloud Documentation

**Project Title:** South Indian Wedding Jewelry Online: Explore, Wishlist, and Shop (EC2, DynamoDB, IAM, SNS)  
**Brand:** Sri Anandha Jewelers  
**Tech Stack:** Python 3, Flask, Boto3, HTML5/CSS3/JavaScript (Jinja2 templates), Amazon EC2, Amazon DynamoDB, AWS IAM, Amazon SNS

---

## 1. Project Overview & Problem Statement

### Overview
Sri Anandha Jewelers is a virtual bridal jewelry exhibition and e-commerce web application tailored for traditional South Indian wedding jewelry—including Lakshmi Kasu Malas, Manga Malas, Kemp Padakkam Chokers, Nakshi Oddiyanams, Peacock Jhumkas, Netti Chuttis, Vankis, Palakka Necklaces, and Gutta Pusalu Harams. Visitors can register, log in, browse and filter the 22K BIS hallmarked collection, save pieces to a Wishlist, move favorites to a Shopping Cart, take an educational Traditional Jewelry Quiz to unlock a **10% discount coupon**, view their coupon and order history on a **User Dashboard**, and complete insured checkout with the 10% discount applied.

### Problem Statement
Customers seeking authentic South Indian bridal jewelry frequently struggle to explore a curated exhibition online, compare traditional craft styles, save favorites, or learn the cultural heritage behind classic designs before purchasing. Meanwhile, boutique jewelers need a secure, low-maintenance cloud platform that keeps customer profiles, wishlists, carts, quiz coupons, and orders unified in one resilient database without embedding sensitive AWS credentials in source code.

---

## 2. Folder Structure

The project intentionally keeps all Python backend logic in a single `app.py` file, all frontend HTML/CSS/JS inside `templates/`, and **no `static/` directory**:

```text
sri-anandha-jewelers-cloud/
├── app.py                     # Complete Flask backend & Boto3 AWS integrations
├── requirements.txt           # Flask, boto3, Werkzeug, gunicorn
├── .env.example               # Sample environment variables (Region, SNS ARN, Table names)
├── README.md                  # Quickstart guide
├── PROJECT_DOCUMENTATION.md   # Full architecture, AWS Console setup & testing guide
└── templates/                 # All HTML templates with embedded CSS & JavaScript
    ├── base.html              # Master layout, navbar, live badges, shared CSS/JS & SVG art
    ├── index.html             # Bridal exhibition homepage & AWS stack overview
    ├── collection.html        # Filterable/searchable jewelry catalog
    ├── jewelry_detail.html    # Full specs, heritage notes, wishlist/cart actions
    ├── register.html          # Customer registration
    ├── login.html             # Customer login
    ├── wishlist.html          # Saved favorites + Move to Cart / Remove
    ├── cart.html              # Shopping cart, quantity updates, GST & coupon preview
    ├── quiz.html              # 6-question Traditional Jewelry Quiz + instant grading
    ├── dashboard.html         # User profile, 10% coupon card, stats & order history
    ├── checkout.html          # Delivery details, 10% coupon validation & order placement
    └── order_confirmation.html# Order receipt, savings summary & SNS badge
```

---

## 3. Objective 1 — Core Cloud Services & Architecture

| AWS Service / SDK | Role in Sri Anandha Jewelers | Where It Sits in the Architecture |
|---|---|---|
| **Amazon EC2** | Virtual compute server hosting the Python Flask + Gunicorn web application (`0.0.0.0:5000` / port 80). | **Application / Compute Tier** inside a VPC Public Subnet, protected by an EC2 Security Group. |
| **Amazon DynamoDB** | Fully managed serverless NoSQL database storing Users (with quiz coupons), Jewelry catalog, Wishlists, Carts, and Orders. | **Persistence / Database Tier** accessed over HTTPS via AWS Regional endpoints using `boto3`. |
| **AWS IAM (Instance Role)** | Grants the EC2 instance temporary, auto-rotated credentials and least-privilege permissions to read/write the 5 DynamoDB tables and publish to SNS. | **Security & Identity Layer** attached directly to the EC2 Instance Profile (zero hardcoded access keys). |
| **Amazon SNS** | Publishes automated notifications when a user registers, unlocks a 10% quiz coupon, or completes an order. | **Messaging / Notification Tier** triggered asynchronously via `sns_client.publish()`. |
| **Boto3 (AWS SDK for Python)** | Official Python SDK used inside `app.py` to create the `dynamodb` resource and `sns` client and execute CRUD/publish operations. | **Integration Layer** inside `app.py` bridging Flask routes and AWS APIs. |

### Architecture Diagram

```text
+-------------------+       HTTPS / HTTP        +-------------------------------------+
|   Customer        | ------------------------> |   Amazon EC2 Instance               |
|   Web Browser     | <------------------------ |   Flask Web App (app.py) + Boto3    |
+-------------------+      HTML / JSON          +------------------+------------------+
                                                                   |
                                           Assumes EC2 Instance    |
                                           Profile (AWS IAM Role)  |
                                                                   v
                              +------------------------------------+------------------------------------+
                              |                                                                         |
                              v                                                                         v
             +-----------------------------------+                                   +-----------------------------------+
             |        Amazon DynamoDB            |                                   |           Amazon SNS              |
             |  1. SriAnandha_Users              |                                   |  Topic: SriAnandhaJewelersAlerts  |
             |  2. SriAnandha_Jewelry            |                                   |  -> Email / SMS Subscribers       |
             |  3. SriAnandha_Wishlist           |                                   +-----------------------------------+
             |  4. SriAnandha_Cart               |
             |  5. SriAnandha_Orders             |
             +-----------------------------------+
```

---

## 4. Objective 2 — End-to-End Application Request Flow

1. **User Request Arrives at EC2:** A shopper opens the site in their browser and interacts with Flask routes (for example, saving an item to Wishlist or submitting the Heritage Quiz).
2. **Route Protection (`@login_required`):** Flask checks `session["user_id"]`. Unauthenticated requests to protected routes (`/wishlist`, `/cart`, `/quiz`, `/dashboard`, `/checkout`, `/order/<id>`) are redirected to `/login` (or return `401 Unauthorized` for AJAX calls).
3. **IAM Credential Resolution:** `boto3` inside `app.py` automatically fetches short-lived IAM credentials from the EC2 Instance Metadata Service (IMDSv2)—no `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` is stored in code.
4. **DynamoDB Read/Write:**
   - **Wishlist Flow:** `POST /wishlist/add/<id>` writes `(user_id, jewelry_id, added_at)` to `SriAnandha_Wishlist`. `POST /wishlist/move-to-cart/<id>` adds/increments the item in `SriAnandha_Cart` and deletes it from `SriAnandha_Wishlist`.
   - **Quiz & Coupon Flow:** `POST /quiz` grades the 6 answers on the server. If score `>= 4`, `app.py` generates a unique code (`ANANDHA10-XXXX`), sets `coupon_status = "ACTIVE"` in `SriAnandha_Users`, and sends an SNS alert.
   - **Checkout Flow:** `POST /checkout` re-reads the user's profile and cart from DynamoDB, verifies `coupon_status == "ACTIVE"` on the server, applies the 10% discount + 3% GST, writes the order to `SriAnandha_Orders`, marks `coupon_status = "USED"` in `SriAnandha_Users`, clears `SriAnandha_Cart`, decrements item stock in `SriAnandha_Jewelry`, and publishes an SNS order confirmation.

---

## 5. Objective 3 — Flask Routes & DynamoDB Mapping

| Route | Methods | Auth | Purpose | DynamoDB Tables / AWS Services |
|---|---|---|---|---|
| `/` | GET | Public | Exhibition homepage & featured bridal pieces | Reads `SriAnandha_Jewelry` (auto-seeds 12 pieces if empty) |
| `/collection` | GET | Public | Filter by category/craft style, search & sort | Reads `SriAnandha_Jewelry` |
| `/jewelry/<jewelry_id>` | GET | Public | Detailed specifications & heritage note | Reads `SriAnandha_Jewelry` |
| `/register` | GET, POST | Public | Hash password (`Werkzeug`) & register user | Reads/Writes `SriAnandha_Users`, publishes welcome SNS |
| `/login` | GET, POST | Public | Verify password hash & start Flask session | Reads `SriAnandha_Users` |
| `/logout` | GET | Public | Clear user session | — |
| `/wishlist` | GET | Protected | View saved jewelry items | Reads `SriAnandha_Wishlist`, `SriAnandha_Jewelry` |
| `/wishlist/add/<id>` | POST | Protected | Save item to Wishlist (AJAX or form) | Writes `SriAnandha_Wishlist` |
| `/wishlist/remove/<id>` | POST | Protected | Remove item from Wishlist | Deletes from `SriAnandha_Wishlist` |
| `/wishlist/move-to-cart/<id>` | POST | Protected | Move item from Wishlist to Cart | Writes `SriAnandha_Cart`, deletes `SriAnandha_Wishlist` |
| `/cart` | GET | Protected | View cart items, subtotal, discount & GST | Reads `SriAnandha_Cart`, `SriAnandha_Jewelry`, `SriAnandha_Users` |
| `/cart/add/<id>` | POST | Protected | Add/increment piece in Cart | Reads `SriAnandha_Jewelry`, writes `SriAnandha_Cart` |
| `/cart/update/<id>` | POST | Protected | Update item quantity (capped by stock) | Writes/Deletes `SriAnandha_Cart` |
| `/cart/remove/<id>` | POST | Protected | Remove item from Cart | Deletes from `SriAnandha_Cart` |
| `/quiz` | GET, POST | Protected | 6-question quiz; >= 4/6 unlocks 10% coupon | Updates `SriAnandha_Users`, publishes SNS alert |
| `/dashboard` | GET | Protected | Shows profile, 10% coupon card & orders | Reads `SriAnandha_Users`, `SriAnandha_Orders` |
| `/checkout` | GET, POST | Protected | Validates coupon, computes totals, places order | Reads/Updates `Users`, `Jewelry`, `Cart`; writes `Orders`; publishes SNS |
| `/order/<order_id>` | GET | Protected | Owner-verified order confirmation receipt | Reads `SriAnandha_Orders` |
| `/health` | GET | Public | JSON health status for EC2/monitoring | Scans 1 item from `SriAnandha_Jewelry` |

---

## 6. DynamoDB Database Design & Manual AWS Console Setup

### Table Summary

| # | Table Name | Partition Key (Type) | Sort Key (Type) | Key Attributes Stored |
|---|---|---|---|---|
| 1 | `SriAnandha_Users` | `user_id` (String — email) | *None* | `full_name`, `email`, `phone`, `password_hash`, `created_at`, `quiz_passed`, `quiz_score`, `quiz_attempts`, `coupon_code`, `coupon_discount_percent`, `coupon_status` (`NONE`/`ACTIVE`/`USED`), `coupon_earned_at`, `coupon_used_at` |
| 2 | `SriAnandha_Jewelry` | `jewelry_id` (String — e.g. `JWL001`) | *None* | `name`, `category`, `craft_style`, `purity`, `weight_grams`, `price`, `stock`, `occasion`, `badge`, `featured`, `svg_motif`, `description`, `heritage_note` |
| 3 | `SriAnandha_Wishlist` | `user_id` (String) | `jewelry_id` (String) | `added_at` |
| 4 | `SriAnandha_Cart` | `user_id` (String) | `jewelry_id` (String) | `quantity`, `updated_at` |
| 5 | `SriAnandha_Orders` | `order_id` (String — e.g. `SAJ-20261217-A1B2C3`) | *None* | `user_id`, `customer_name`, `phone`, `shipping_address`, `city`, `state`, `pincode`, `payment_method`, `items`, `subtotal`, `discount_percent`, `discount_amount`, `coupon_code`, `gst_amount`, `total_amount`, `status`, `created_at` |

> **Beginner Note on Catalog Seeding:** Once `SriAnandha_Jewelry` exists in DynamoDB, `app.py` automatically detects if it is empty on the first visit and batch-writes all 12 curated South Indian bridal jewelry pieces via `batch_writer()`.

### Step-by-Step Instructions to Create Tables Manually in AWS Console

1. Sign in to the **AWS Management Console** and switch to your target region (for example, **Asia Pacific (Mumbai) — `ap-south-1`**).
2. Open **Amazon DynamoDB** from the Services menu and click **Tables** -> **Create table**.
3. Create each of the 5 tables below using **On-demand** capacity mode (ideal for student/showcase workloads with zero idle cost):
   - **Table 1:**
     - Table name: `SriAnandha_Users`
     - Partition key: `user_id` (`String`)
     - Sort key: *(leave blank)* -> Click **Create table**.
   - **Table 2:**
     - Table name: `SriAnandha_Jewelry`
     - Partition key: `jewelry_id` (`String`)
     - Sort key: *(leave blank)* -> Click **Create table**.
   - **Table 3:**
     - Table name: `SriAnandha_Wishlist`
     - Partition key: `user_id` (`String`)
     - Sort key: `jewelry_id` (`String`) -> Click **Create table**.
   - **Table 4:**
     - Table name: `SriAnandha_Cart`
     - Partition key: `user_id` (`String`)
     - Sort key: `jewelry_id` (`String`) -> Click **Create table**.
   - **Table 5:**
     - Table name: `SriAnandha_Orders`
     - Partition key: `order_id` (`String`)
     - Sort key: *(leave blank)* -> Click **Create table**.
4. Wait until all 5 tables show status **Active**.

### Connecting Tables in `app.py` via Boto3
In `app.py`:
```python
dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
users_table = dynamodb.Table(USERS_TABLE_NAME)
jewelry_table = dynamodb.Table(JEWELRY_TABLE_NAME)
wishlist_table = dynamodb.Table(WISHLIST_TABLE_NAME)
cart_table = dynamodb.Table(CART_TABLE_NAME)
orders_table = dynamodb.Table(ORDERS_TABLE_NAME)
```

---

## 7. Objective 4 — Coupon Design, IAM Permissions & Security Group Rules

### Coupon Lifecycle & Anti-Tampering Design
1. **Server-Side Grading:** Quiz answers are checked exclusively in Python (`QUIZ_QUESTIONS` in `app.py`), preventing browser-side score manipulation.
2. **One-Time Coupon Binding:** Passing with `>= 4/6` generates `ANANDHA10-XXXX`, saves `coupon_status = "ACTIVE"` in `SriAnandha_Users`, and displays it on `/dashboard`.
3. **Checkout Validation & Redemption:** On `POST /checkout`, `app.py` reads the user's record from `SriAnandha_Users` and verifies `coupon_status == "ACTIVE"` and `entered_code == user["coupon_code"]`. After creating the order in `SriAnandha_Orders`, `app.py` updates `coupon_status = "USED"` so the 10% coupon cannot be reused across multiple orders.

### Least-Privilege AWS IAM Policy for EC2 Role
Create an IAM Role (e.g., `SriAnandhaEC2Role`) with Trusted Entity **AWS Service -> EC2**, and attach this inline policy (replace `<REGION>` and `<ACCOUNT_ID>`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "SriAnandhaDynamoDBAccess",
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "dynamodb:Query",
        "dynamodb:Scan",
        "dynamodb:BatchWriteItem"
      ],
      "Resource": [
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Users",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Jewelry",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Wishlist",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Cart",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Orders"
      ]
    },
    {
      "Sid": "SriAnandhaSNSPublish",
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:<REGION>:<ACCOUNT_ID>:SriAnandhaJewelersAlerts"
    }
  ]
}
```

### Amazon EC2 Security Group Rules

| Direction | Type | Protocol | Port | Source / Destination | Purpose |
|---|---|---|---|---|---|
| **Inbound** | SSH | TCP | `22` | `<Your-Admin-IP>/32` | Secure SSH administration only from your IP |
| **Inbound** | Custom TCP | TCP | `5000` | `0.0.0.0/0` | Direct Flask/Gunicorn access during testing |
| **Inbound** | HTTP | TCP | `80` | `0.0.0.0/0` | Public web traffic (if fronted by Nginx/ALB) |
| **Inbound** | HTTPS | TCP | `443` | `0.0.0.0/0` | Encrypted TLS web traffic (with ACM/Nginx) |
| **Outbound** | All Traffic | All | All | `0.0.0.0/0` | Allows EC2 to reach regional DynamoDB & SNS endpoints |

---

## 8. Amazon SNS Setup Instructions

1. Open **Amazon SNS** in AWS Console (same region as EC2 and DynamoDB).
2. Click **Topics** -> **Create topic**:
   - Type: **Standard**
   - Name: `SriAnandhaJewelersAlerts`
   - Click **Create topic** and copy the **Topic ARN**.
3. Click **Create subscription**:
   - Protocol: **Email** (or **SMS**)
   - Endpoint: Enter your email address -> Click **Create subscription**.
4. Open your inbox and click **Confirm subscription** in the AWS confirmation email.
5. Export the ARN on EC2 as `SNS_TOPIC_ARN` before starting `app.py`.

---

## 9. Objective 6 — Deploying the Complete Platform on Amazon EC2

1. **Launch EC2 Instance:**
   - AMI: **Amazon Linux 2023** (or **Ubuntu 22.04 LTS**)
   - Instance Type: `t2.micro` or `t3.micro` (Free Tier eligible)
   - IAM Instance Profile: Select `SriAnandhaEC2Role`
   - Security Group: Attach the Security Group configured in Section 7.
2. **Connect & Install Dependencies:**
   ```bash
   ssh -i your-key.pem ec2-user@<EC2-PUBLIC-IP>
   sudo dnf update -y
   sudo dnf install -y python3 python3-pip git
   ```
3. **Upload Project & Install Python Packages:**
   ```bash
   cd ~/sri-anandha-jewelers-cloud
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
4. **Configure Environment Variables & Run:**
   ```bash
   export AWS_REGION="ap-south-1"
   export FLASK_SECRET_KEY="generate-a-long-random-secret-key"
   export SNS_TOPIC_ARN="arn:aws:sns:ap-south-1:123456789012:SriAnandhaJewelersAlerts"
   export DEMO_MODE="false"

   # Development / quick test:
   python3 app.py

   # Production WSGI server (recommended on EC2):
   gunicorn --bind 0.0.0.0:5000 --workers 2 app:app
   ```
5. **Verify Live Endpoint:**
   Visit `http://<EC2-PUBLIC-IP>:5000/health` — it should return HTTP `200` with `"dynamodb_reachable": true`.

---

## 10. Objective 5 — Testing Features & Access Control Checklist

| # | Test Case | Steps on Live EC2 Server | Expected Result |
|---|---|---|---|
| 1 | **Health & IAM Verification** | Open `GET /health` | Returns `200 OK`, `"storage_mode": "dynamodb"`, `"dynamodb_reachable": true`. |
| 2 | **Login Protection** | While logged out, visit `/wishlist`, `/cart`, `/quiz`, `/dashboard`, or `/checkout` | Redirected to `/login` with a flash prompt; unauthorized users cannot access `/order/<id>`. |
| 3 | **Registration & DynamoDB Persistence** | Submit `/register` | User saved in `SriAnandha_Users` with hashed password; welcome SNS email sent. |
| 4 | **Catalog Auto-Seed & Filters** | Visit `/collection`, filter by Category (`Haram`) and Craft (`Temple Nakshi`) | 12 pieces seeded in `SriAnandha_Jewelry`; filters return matching pieces. |
| 5 | **Wishlist & Move to Cart** | Click heart icon on a piece, open `/wishlist`, click **Move to Cart** | Item appears in `SriAnandha_Wishlist`, then moves to `SriAnandha_Cart` and disappears from Wishlist. |
| 6 | **Quiz Fail vs Pass** | Submit `/quiz` with `< 4` correct, then retake with `>= 4` correct | First attempt warns to retry; passing generates `ANANDHA10-XXXX`, saves `coupon_status = ACTIVE` in `SriAnandha_Users`, sends SNS alert. |
| 7 | **Dashboard Coupon Display** | Open `/dashboard` | Displays active 10% coupon code, `ACTIVE` badge, quiz score, and past orders. |
| 8 | **10% Discount & Single-Use Guard** | Complete `/checkout` with coupon checked, then start a second checkout | First order deducts exact 10% + 3% GST, creates record in `SriAnandha_Orders`, clears cart, sets coupon to `USED`, sends SNS email; second checkout shows coupon already redeemed. |

# Sri Anandha Jewelers — South Indian Wedding Jewelry Platform

A Flask + Boto3 virtual bridal jewelry exhibition and online store for **Sri Anandha Jewelers**, powered by **Amazon EC2**, **Amazon DynamoDB**, **AWS IAM**, and **Amazon SNS**.

## Key Features
- **Explore Bridal Collection:** 12 curated 22K South Indian wedding jewelry designs (Kasu Mala, Manga Mala, Kemp Choker, Oddiyanam, Peacock Jhumkas, Netti Chutti, Vanki, Palakka, Gutta Pusalu) with search, category/craft filters, and inline SVG artwork.
- **Customer Authentication:** Secure registration and login with Werkzeug password hashing and `@login_required` route protection.
- **Wishlist & Shopping Cart:** Save favorite pieces to DynamoDB (`SriAnandha_Wishlist`), move items directly to the cart (`SriAnandha_Cart`), and adjust quantities.
- **Traditional Jewelry Quiz (10% Coupon):** Answer 4 of 6 heritage questions correctly to unlock a one-time 10% discount coupon saved to your user profile (`SriAnandha_Users`) and displayed on your **User Dashboard**.
- **Checkout & Notifications:** Server-side 10% coupon verification, 3% GST calculation, order storage (`SriAnandha_Orders`), stock updates, and **Amazon SNS** email/SMS notifications.

## Project Structure
- `app.py` — Complete Flask backend & AWS Boto3 integration (DynamoDB + SNS + IAM Role).
- `templates/` — All HTML, CSS, and JavaScript inside Jinja2 templates (no `static/` folder).
- `requirements.txt` — Python dependencies.
- `.env.example` — Environment configuration template.
- `PROJECT_DOCUMENTATION.md` — Full documentation including DynamoDB manual console creation steps, IAM JSON policy, Security Group rules, SNS setup, EC2 deployment, and testing checklist.

## Quick Start

### 1. Run on Amazon EC2 (DynamoDB + IAM + SNS)
1. Create the 5 DynamoDB tables (`SriAnandha_Users`, `SriAnandha_Jewelry`, `SriAnandha_Wishlist`, `SriAnandha_Cart`, `SriAnandha_Orders`) as detailed in [PROJECT_DOCUMENTATION.md](PROJECT_DOCUMENTATION.md).
2. Attach an IAM Role to your EC2 instance with DynamoDB + SNS permissions.
3. Install packages and start the server:
   ```bash
   pip install -r requirements.txt
   export AWS_REGION=ap-south-1
   export FLASK_SECRET_KEY=change-this-secret
   export SNS_TOPIC_ARN=arn:aws:sns:ap-south-1:123456789012:SriAnandhaJewelersAlerts
   python3 app.py
   ```

### 2. Local Offline UI Preview (Optional)
If you want to preview the website locally before creating AWS tables:
```bash
pip install -r requirements.txt
# PowerShell:
$env:DEMO_MODE="true"
python app.py
```
Open `http://localhost:5000` in your browser.

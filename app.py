"""
Sri Anandha Jewelers - South Indian Wedding Jewelry Online Platform
===================================================================
Flask web application hosted on Amazon EC2, using Amazon DynamoDB for
persistent storage, Amazon SNS for customer notifications, and an AWS IAM Role
(via boto3 default credential chain) for secure, credential-free access.
"""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from functools import wraps
import logging
import os
import uuid

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import BotoCoreError, ClientError
from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

# ------------------------------------------------------------------------------
# Logging & Flask App Initialization
# ------------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("sri_anandha_jewelers")

app = Flask(__name__)
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY", "sri-anandha-dev-secret-change-on-ec2"
)

# ------------------------------------------------------------------------------
# AWS Configuration (Uses EC2 IAM Role automatically — no hardcoded AWS keys)
# ------------------------------------------------------------------------------
AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "").strip()
DEMO_MODE = os.environ.get("DEMO_MODE", "false").lower() == "true"

USERS_TABLE_NAME = os.environ.get("USERS_TABLE", "SriAnandha_Users")
JEWELRY_TABLE_NAME = os.environ.get("JEWELRY_TABLE", "SriAnandha_Jewelry")
WISHLIST_TABLE_NAME = os.environ.get("WISHLIST_TABLE", "SriAnandha_Wishlist")
CART_TABLE_NAME = os.environ.get("CART_TABLE", "SriAnandha_Cart")
ORDERS_TABLE_NAME = os.environ.get("ORDERS_TABLE", "SriAnandha_Orders")

if not DEMO_MODE:
    dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
    sns_client = boto3.client("sns", region_name=AWS_REGION)
    users_table = dynamodb.Table(USERS_TABLE_NAME)
    jewelry_table = dynamodb.Table(JEWELRY_TABLE_NAME)
    wishlist_table = dynamodb.Table(WISHLIST_TABLE_NAME)
    cart_table = dynamodb.Table(CART_TABLE_NAME)
    orders_table = dynamodb.Table(ORDERS_TABLE_NAME)
else:
    dynamodb = None
    sns_client = None
    users_table = jewelry_table = wishlist_table = cart_table = orders_table = None

# ------------------------------------------------------------------------------
# Curated South Indian Bridal Jewelry Catalog (Auto-seeded to DynamoDB)
# ------------------------------------------------------------------------------
SEED_JEWELRY = [
    {
        "jewelry_id": "JWL001",
        "name": "Lakshmi Kasu Mala Bridal Haram",
        "category": "Haram",
        "craft_style": "Temple Nakshi",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("92.5"),
        "price": Decimal("685000"),
        "stock": 4,
        "occasion": "Muhurtham Bridal",
        "badge": "Bridal Signature",
        "featured": True,
        "svg_motif": "kasu_haram",
        "description": (
            "Handcrafted long temple haram featuring overlapping Goddess Lakshmi gold "
            "coins (kasu) crowned by a traditional temple gopuram pendant with Kemp rubies."
        ),
        "heritage_note": (
            "Worn across Tamil Nadu, Andhra Pradesh, and Kerala weddings as an emblem "
            "of Ashtalakshmi prosperity and auspicious beginnings."
        ),
    },
    {
        "jewelry_id": "JWL002",
        "name": "Mayura Manga Mala Necklace",
        "category": "Necklace",
        "craft_style": "Kemp & Temple",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("68.0"),
        "price": Decimal("512000"),
        "stock": 5,
        "occasion": "Muhurtham & Reception",
        "badge": "Heirloom Craft",
        "featured": True,
        "svg_motif": "manga_mala",
        "description": (
            "Classic paisley mango-bud motifs (manga) inlaid with cabochon Kemp rubies "
            "and emeralds, linked around a sculpted peacock centerpiece."
        ),
        "heritage_note": (
            "The mango motif symbolizes fertility, abundance, and timeless Dravidian "
            "temple artistry passed down through generations."
        ),
    },
    {
        "jewelry_id": "JWL003",
        "name": "Kemp Padakkam Bridal Choker",
        "category": "Choker",
        "craft_style": "Kemp Temple",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("54.0"),
        "price": Decimal("418000"),
        "stock": 6,
        "occasion": "Engagement & Muhurtham",
        "badge": "Bestseller",
        "featured": True,
        "svg_motif": "kemp_choker",
        "description": (
            "Close-fitting bridal choker framed with red and green Kemp stones, "
            "pearls, and delicate gold ghungroo drops along the lower rim."
        ),
        "heritage_note": (
            "Inspired by classical Bharatanatyam and Chettinad bridal ensembles, "
            "designed to layer seamlessly above a long Kasu or Manga Haram."
        ),
    },
    {
        "jewelry_id": "JWL004",
        "name": "Naga Nakshi Bridal Oddiyanam",
        "category": "Waistband",
        "craft_style": "Antique Nakshi",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("118.0"),
        "price": Decimal("865000"),
        "stock": 3,
        "occasion": "Muhurtham Bridal",
        "badge": "Masterpiece",
        "featured": True,
        "svg_motif": "oddiyanam",
        "description": (
            "Sculpted temple waist belt featuring Gajalakshmi embossing, antique matte "
            "finish, and articulated side panels that drape gracefully over Kanjeevaram silk."
        ),
        "heritage_note": (
            "Traditional Vanki-style and Oddiyanam waist ornaments anchor the bridal "
            "pallu and signify royal South Indian bridal grace."
        ),
    },
    {
        "jewelry_id": "JWL005",
        "name": "Peacock Jhumka & Mattal Set",
        "category": "Earrings",
        "craft_style": "Temple Nakshi",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("32.5"),
        "price": Decimal("248000"),
        "stock": 8,
        "occasion": "Wedding & Sangeet",
        "badge": "Classic Pair",
        "featured": True,
        "svg_motif": "jhumka",
        "description": (
            "Bell-shaped temple jhumkas crowned with dancing peacocks, Kemp accents, "
            "and matching three-strand pearl ear chains (kanchain / mattal)."
        ),
        "heritage_note": (
            "Mattal ear chains distribute weight across the hair while framing the "
            "bride's profile during traditional wedding rituals."
        ),
    },
    {
        "jewelry_id": "JWL006",
        "name": "Surya-Chandra Netti Chutti",
        "category": "Hair Ornament",
        "craft_style": "Kemp & Pearls",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("26.0"),
        "price": Decimal("195000"),
        "stock": 7,
        "occasion": "Muhurtham Bridal",
        "badge": "Bridal Essential",
        "featured": False,
        "svg_motif": "netti_chutti",
        "description": (
            "Traditional South Indian forehead ornament combining a central floral "
            "maang tikka with twin pearl-trimmed side bands (thalaisaman)."
        ),
        "heritage_note": (
            "Paired with sun and moon hair pins (Surya Prabhai & Chandra Prabhai), "
            "representing cosmic harmony for the bride."
        ),
    },
    {
        "jewelry_id": "JWL007",
        "name": "Kundan & Gold Vanki Armlet",
        "category": "Armlet",
        "craft_style": "Antique Matte",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("41.0"),
        "price": Decimal("310000"),
        "stock": 5,
        "occasion": "Muhurtham Bridal",
        "badge": "Rare Design",
        "featured": False,
        "svg_motif": "vanki",
        "description": (
            "Iconic inverted-V South Indian bridal armlet (Bajuband / Vanki) set "
            "with uncut stones and central peacock relief."
        ),
        "heritage_note": (
            "Its distinctive chevron arch mirrors the sacred temple arch and stays "
            "comfortably fitted over bridal silk blouse sleeves."
        ),
    },
    {
        "jewelry_id": "JWL008",
        "name": "Ashtalakshmi Temple Kada Bangles (Pair)",
        "category": "Bangles",
        "craft_style": "Temple Nakshi",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("58.0"),
        "price": Decimal("439000"),
        "stock": 6,
        "occasion": "Wedding & Festive",
        "badge": "Handcrafted",
        "featured": True,
        "svg_motif": "bangles",
        "description": (
            "Pair of wide screw-clasp gold kadas carved in high-relief Nakshi work "
            "depicting the eight forms of Goddess Lakshmi."
        ),
        "heritage_note": (
            "Finished with antique geru patina in recessed grooves to accentuate "
            "every miniature temple carving."
        ),
    },
    {
        "jewelry_id": "JWL009",
        "name": "Palakka Malabar Bridal Necklace",
        "category": "Necklace",
        "craft_style": "Palakka Enamel",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("46.5"),
        "price": Decimal("352000"),
        "stock": 5,
        "occasion": "Kerala & Coastal Wedding",
        "badge": "Regional Heritage",
        "featured": False,
        "svg_motif": "palakka",
        "description": (
            "Signature emerald-green glass-enamel leaf motifs bordered in 22K gold "
            "wirework, creating a luminous contrast on ivory Kasavu silk."
        ),
        "heritage_note": (
            "Palakka leaves symbolize nature's vitality and remain an indispensable "
            "part of traditional Travancore and Malabar bridal trousseaus."
        ),
    },
    {
        "jewelry_id": "JWL010",
        "name": "Gutta Pusalu Pearl Bridal Haram",
        "category": "Haram",
        "craft_style": "Pearl & Kemp",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("74.0"),
        "price": Decimal("548000"),
        "stock": 4,
        "occasion": "Telugu & Tamil Bridal",
        "badge": "Royal Edition",
        "featured": False,
        "svg_motif": "gutta_pusalu",
        "description": (
            "Cascading clusters of freshwater pearls fringed beneath gold floral "
            "medallions studded with ruby cabochons and emerald drops."
        ),
        "heritage_note": (
            "Named after coastal Andhra 'shoals of small fish' pearl clusters that "
            "shimmer with every step down the wedding mandapam."
        ),
    },
    {
        "jewelry_id": "JWL011",
        "name": "Mullai Mottu Jasmine Bud Mala",
        "category": "Necklace",
        "craft_style": "Filigree Gold",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("49.0"),
        "price": Decimal("372000"),
        "stock": 7,
        "occasion": "Haldi & Muhurtham",
        "badge": "Artisan Pick",
        "featured": False,
        "svg_motif": "mullai_mottu",
        "description": (
            "Supple multi-row gold garland crafted from hundreds of miniature pointed "
            "jasmine buds (mullai mottu) woven on fine gold links."
        ),
        "heritage_note": (
            "Inspired by sacred temple jasmine garlands offered during South Indian "
            "wedding ceremonies."
        ),
    },
    {
        "jewelry_id": "JWL012",
        "name": "Complete Kalyana Mandapam Bridal Suite",
        "category": "Bridal Set",
        "craft_style": "Temple Nakshi",
        "purity": "22K BIS Hallmarked Gold",
        "weight_grams": Decimal("210.0"),
        "price": Decimal("1540000"),
        "stock": 2,
        "occasion": "Grand Muhurtham",
        "badge": "Flagship Suite",
        "featured": True,
        "svg_motif": "bridal_suite",
        "description": (
            "Curated five-piece bridal curation uniting a Lakshmi Kasu Haram, Kemp "
            "Choker, Peacock Jhumkas, Netti Chutti, and Nakshi Oddiyanam."
        ),
        "heritage_note": (
            "Designed as a unified heirloom suite by Sri Anandha master goldsmiths "
            "in Coimbatore and Mylapore."
        ),
    },
]

# ------------------------------------------------------------------------------
# Traditional South Indian Wedding Jewelry Quiz Questions
# ------------------------------------------------------------------------------
QUIZ_QUESTIONS = [
    {
        "id": "q1",
        "question": "Which traditional South Indian necklace is crafted from overlapping gold coins embossed with Goddess Lakshmi?",
        "options": [
            "Palakka Mala",
            "Kasu Mala",
            "Mullai Mottu Mala",
            "Vanki Armlet",
        ],
        "answer": 1,
        "explanation": "Kasu Mala ('coin garland') links overlapping gold coins featuring Goddess Lakshmi to symbolize prosperity.",
    },
    {
        "id": "q2",
        "question": "What motif gives the iconic 'Manga Mala' bridal necklace its name?",
        "options": [
            "Sacred Lotus Petals",
            "Temple Pillars",
            "Paisley Mango Buds",
            "Ocean Shells",
        ],
        "answer": 2,
        "explanation": "'Manga' in Tamil and Malayalam means mango—symbolizing abundance and eternal auspiciousness.",
    },
    {
        "id": "q3",
        "question": "What are the deep crimson and emerald cabochon stones traditionally set in South Indian Temple Jewelry called?",
        "options": [
            "Kemp Stones",
            "Marcasite Chips",
            "Opal Cabochons",
            "Turquoise Beads",
        ],
        "answer": 0,
        "explanation": "Kemp stones (traditionally spinels or ruby-toned glass cabochons) define Nagercoil and Chettinad temple jewelry.",
    },
    {
        "id": "q4",
        "question": "Which bridal ornament is worn around the waist over a Kanjeevaram silk saree during the Muhurtham?",
        "options": [
            "Netti Chutti",
            "Mattal",
            "Oddiyanam",
            "Jhumka",
        ],
        "answer": 2,
        "explanation": "An Oddiyanam (or Vaddanam) is an ornate gold waist belt that secures the bridal saree drape.",
    },
    {
        "id": "q5",
        "question": "In coastal Andhra and Tamil bridal traditions, what does 'Gutta Pusalu' literally refer to?",
        "options": [
            "A shoal of small fish (cascading pearl clusters)",
            "Temple bell earrings",
            "Jasmine flower hair pins",
            "Carved gold bangles",
        ],
        "answer": 0,
        "explanation": "Gutta Pusalu features dense fringes of lustrous pearls resembling a shoal of small fish.",
    },
    {
        "id": "q6",
        "question": "Which traditional ornament attaches to a bride's Jhumka earrings and hooks into the hair to support their weight?",
        "options": [
            "Vanki",
            "Mattal / Kanchain",
            "Padakkam",
            "Kasavu",
        ],
        "answer": 1,
        "explanation": "Mattal (ear chains) connect from the earring post into the hair, adding royal framing and comfort.",
    },
]
QUIZ_PASS_THRESHOLD = 4  # Pass requires at least 4 out of 6 correct answers

# ------------------------------------------------------------------------------
# Demo Mode In-Memory Store (Used ONLY when DEMO_MODE=true for local preview)
# ------------------------------------------------------------------------------
DEMO_STORE = {
    "users": {},
    "jewelry": {item["jewelry_id"]: dict(item) for item in SEED_JEWELRY},
    "wishlist": {},  # {user_id: {jewelry_id: {...}}}
    "cart": {},      # {user_id: {jewelry_id: {...}}}
    "orders": {},    # {order_id: {...}}
}


# ------------------------------------------------------------------------------
# Utility & Formatting Helpers
# ------------------------------------------------------------------------------
def utc_now_iso():
    """Return current UTC timestamp in readable ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def to_native(value):
    """Recursively convert DynamoDB Decimal values to int/float for templates/JSON."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, list):
        return [to_native(v) for v in value]
    if isinstance(value, dict):
        return {k: to_native(v) for k, v in value.items()}
    return value


def to_decimal(value):
    """Convert numeric input to Decimal rounded to 2 decimal places for DynamoDB."""
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@app.template_filter("inr")
def format_inr(amount):
    """Format a number in Indian Rupee grouping (e.g. ₹12,45,000)."""
    try:
        num = int(round(float(amount)))
    except (TypeError, ValueError):
        return "₹0"
    negative = num < 0
    s = str(abs(num))
    if len(s) > 3:
        last_three = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted = ",".join(groups) + "," + last_three
    else:
        formatted = s
    return f"-₹{formatted}" if negative else f"₹{formatted}"


def is_json_request():
    """Return True if the caller explicitly expects a JSON response."""
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.is_json
        or "application/json" in request.headers.get("Accept", "")
    )


def login_required(view_func):
    """Protect routes so only authenticated users can access personal/checkout data."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if is_json_request():
                return jsonify({"ok": False, "error": "Please sign in first."}), 401
            flash("Please sign in to access this feature.", "warning")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped


# ------------------------------------------------------------------------------
# Amazon SNS Helper
# ------------------------------------------------------------------------------
def publish_sns_notification(subject, message):
    """
    Publish an email/SMS notification via Amazon SNS.
    Fails gracefully so customer checkout/quiz never crashes if SNS is unconfigured.
    """
    if DEMO_MODE:
        logger.info("[DEMO SNS] Subject=%s | Message=%s", subject, message)
        return {"sent": False, "mode": "demo", "detail": "Demo mode logged locally"}

    if not SNS_TOPIC_ARN:
        logger.info("SNS_TOPIC_ARN not set; skipping SNS publish for '%s'.", subject)
        return {"sent": False, "mode": "unconfigured", "detail": "SNS_TOPIC_ARN not set"}

    try:
        resp = sns_client.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=subject[:100],
            Message=message,
        )
        message_id = resp.get("MessageId", "")
        logger.info("SNS notification sent. MessageId=%s", message_id)
        return {"sent": True, "mode": "aws_sns", "message_id": message_id}
    except (ClientError, BotoCoreError) as exc:
        logger.warning("Amazon SNS publish failed: %s", exc)
        return {"sent": False, "mode": "error", "detail": str(exc)}


# ------------------------------------------------------------------------------
# Amazon DynamoDB Data Access Layer
# ------------------------------------------------------------------------------
def get_user(user_id):
    if DEMO_MODE:
        user = DEMO_STORE["users"].get(user_id)
        return to_native(dict(user)) if user else None
    resp = users_table.get_item(Key={"user_id": user_id})
    item = resp.get("Item")
    return to_native(item) if item else None


def create_user(user_data):
    if DEMO_MODE:
        DEMO_STORE["users"][user_data["user_id"]] = dict(user_data)
        return
    users_table.put_item(
        Item=user_data,
        ConditionExpression="attribute_not_exists(user_id)",
    )


def update_user_quiz_coupon(user_id, score, passed, coupon_code):
    """Save quiz score and—if passed—persist the 10% coupon under user's profile."""
    now = utc_now_iso()
    if DEMO_MODE:
        user = DEMO_STORE["users"].get(user_id)
        if not user:
            return
        user["quiz_score"] = score
        user["quiz_attempts"] = int(user.get("quiz_attempts", 0)) + 1
        user["quiz_passed"] = bool(user.get("quiz_passed") or passed)
        if passed and user.get("coupon_status", "NONE") == "NONE":
            user["coupon_code"] = coupon_code
            user["coupon_discount_percent"] = 10
            user["coupon_status"] = "ACTIVE"
            user["coupon_earned_at"] = now
        return

    existing = get_user(user_id)
    attempts = int(existing.get("quiz_attempts", 0)) + 1 if existing else 1
    already_has_coupon = existing and existing.get("coupon_status", "NONE") != "NONE"

    if passed and not already_has_coupon:
        users_table.update_item(
            Key={"user_id": user_id},
            UpdateExpression=(
                "SET quiz_score = :s, quiz_attempts = :a, quiz_passed = :p, "
                "coupon_code = :c, coupon_discount_percent = :d, "
                "coupon_status = :st, coupon_earned_at = :ea"
            ),
            ExpressionAttributeValues={
                ":s": score,
                ":a": attempts,
                ":p": True,
                ":c": coupon_code,
                ":d": 10,
                ":st": "ACTIVE",
                ":ea": now,
            },
        )
    else:
        already_passed = bool(existing.get("quiz_passed")) if existing else False
        users_table.update_item(
            Key={"user_id": user_id},
            UpdateExpression=(
                "SET quiz_score = :s, quiz_attempts = :a, quiz_passed = :p"
            ),
            ExpressionAttributeValues={
                ":s": score,
                ":a": attempts,
                ":p": bool(already_passed or passed),
            },
        )


def mark_coupon_used(user_id):
    """Mark the user's 10% quiz coupon as USED after successful checkout."""
    now = utc_now_iso()
    if DEMO_MODE:
        user = DEMO_STORE["users"].get(user_id)
        if user:
            user["coupon_status"] = "USED"
            user["coupon_used_at"] = now
        return
    users_table.update_item(
        Key={"user_id": user_id},
        UpdateExpression="SET coupon_status = :st, coupon_used_at = :ua",
        ExpressionAttributeValues={":st": "USED", ":ua": now},
    )


def seed_jewelry_if_empty():
    """Populate SriAnandha_Jewelry with initial bridal collection if empty."""
    if DEMO_MODE:
        return
    resp = jewelry_table.scan(Limit=1)
    if resp.get("Items"):
        return
    logger.info("Seeding %s with %d bridal jewelry pieces.", JEWELRY_TABLE_NAME, len(SEED_JEWELRY))
    with jewelry_table.batch_writer() as batch:
        for piece in SEED_JEWELRY:
            batch.put_item(Item=piece)


def list_jewelry():
    if DEMO_MODE:
        items = [to_native(dict(v)) for v in DEMO_STORE["jewelry"].values()]
        return sorted(items, key=lambda x: x["jewelry_id"])

    seed_jewelry_if_empty()
    items = []
    resp = jewelry_table.scan()
    items.extend(resp.get("Items", []))
    while "LastEvaluatedKey" in resp:
        resp = jewelry_table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
        items.extend(resp.get("Items", []))
    return sorted([to_native(item) for item in items], key=lambda x: x["jewelry_id"])


def get_jewelry(jewelry_id):
    if DEMO_MODE:
        item = DEMO_STORE["jewelry"].get(jewelry_id)
        return to_native(dict(item)) if item else None
    seed_jewelry_if_empty()
    resp = jewelry_table.get_item(Key={"jewelry_id": jewelry_id})
    item = resp.get("Item")
    return to_native(item) if item else None


def decrement_jewelry_stock(jewelry_id, quantity):
    if DEMO_MODE:
        item = DEMO_STORE["jewelry"].get(jewelry_id)
        if item:
            item["stock"] = max(0, int(item["stock"]) - int(quantity))
        return
    try:
        jewelry_table.update_item(
            Key={"jewelry_id": jewelry_id},
            UpdateExpression="SET stock = stock - :q",
            ConditionExpression="stock >= :q",
            ExpressionAttributeValues={":q": int(quantity)},
        )
    except ClientError as exc:
        logger.warning("Stock update skipped for %s: %s", jewelry_id, exc)


def get_wishlist_ids(user_id):
    if DEMO_MODE:
        return list(DEMO_STORE["wishlist"].get(user_id, {}).keys())
    resp = wishlist_table.query(KeyConditionExpression=Key("user_id").eq(user_id))
    return [item["jewelry_id"] for item in resp.get("Items", [])]


def add_to_wishlist(user_id, jewelry_id):
    now = utc_now_iso()
    if DEMO_MODE:
        DEMO_STORE["wishlist"].setdefault(user_id, {})[jewelry_id] = {
            "user_id": user_id,
            "jewelry_id": jewelry_id,
            "added_at": now,
        }
        return
    wishlist_table.put_item(
        Item={"user_id": user_id, "jewelry_id": jewelry_id, "added_at": now}
    )


def remove_from_wishlist(user_id, jewelry_id):
    if DEMO_MODE:
        DEMO_STORE["wishlist"].get(user_id, {}).pop(jewelry_id, None)
        return
    wishlist_table.delete_item(Key={"user_id": user_id, "jewelry_id": jewelry_id})


def get_cart_entries(user_id):
    """Return raw cart rows {jewelry_id, quantity, updated_at} for a user."""
    if DEMO_MODE:
        return [
            to_native(dict(v))
            for v in DEMO_STORE["cart"].get(user_id, {}).values()
        ]
    resp = cart_table.query(KeyConditionExpression=Key("user_id").eq(user_id))
    return [to_native(item) for item in resp.get("Items", [])]


def set_cart_quantity(user_id, jewelry_id, quantity):
    now = utc_now_iso()
    qty = max(1, min(10, int(quantity)))
    if DEMO_MODE:
        DEMO_STORE["cart"].setdefault(user_id, {})[jewelry_id] = {
            "user_id": user_id,
            "jewelry_id": jewelry_id,
            "quantity": qty,
            "updated_at": now,
        }
        return
    cart_table.put_item(
        Item={
            "user_id": user_id,
            "jewelry_id": jewelry_id,
            "quantity": qty,
            "updated_at": now,
        }
    )


def remove_from_cart(user_id, jewelry_id):
    if DEMO_MODE:
        DEMO_STORE["cart"].get(user_id, {}).pop(jewelry_id, None)
        return
    cart_table.delete_item(Key={"user_id": user_id, "jewelry_id": jewelry_id})


def clear_cart(user_id):
    if DEMO_MODE:
        DEMO_STORE["cart"].pop(user_id, None)
        return
    entries = get_cart_entries(user_id)
    if not entries:
        return
    with cart_table.batch_writer() as batch:
        for entry in entries:
            batch.delete_item(
                Key={"user_id": user_id, "jewelry_id": entry["jewelry_id"]}
            )


def create_order(order_data):
    if DEMO_MODE:
        DEMO_STORE["orders"][order_data["order_id"]] = dict(order_data)
        return
    orders_table.put_item(Item=order_data)


def get_order(order_id):
    if DEMO_MODE:
        item = DEMO_STORE["orders"].get(order_id)
        return to_native(dict(item)) if item else None
    resp = orders_table.get_item(Key={"order_id": order_id})
    item = resp.get("Item")
    return to_native(item) if item else None


def list_user_orders(user_id):
    if DEMO_MODE:
        orders = [
            to_native(dict(o))
            for o in DEMO_STORE["orders"].values()
            if o.get("user_id") == user_id
        ]
        return sorted(orders, key=lambda x: x.get("created_at", ""), reverse=True)
    items = []
    resp = orders_table.scan(FilterExpression=Attr("user_id").eq(user_id))
    items.extend(resp.get("Items", []))
    while "LastEvaluatedKey" in resp:
        resp = orders_table.scan(
            FilterExpression=Attr("user_id").eq(user_id),
            ExclusiveStartKey=resp["LastEvaluatedKey"],
        )
        items.extend(resp.get("Items", []))
    return sorted(
        [to_native(item) for item in items],
        key=lambda x: x.get("created_at", ""),
        reverse=True,
    )


def build_hydrated_cart(user_id):
    """Join user cart entries with full jewelry metadata and compute subtotal."""
    entries = get_cart_entries(user_id)
    if not entries:
        return [], 0
    catalog = {item["jewelry_id"]: item for item in list_jewelry()}
    hydrated = []
    subtotal = 0
    for entry in entries:
        piece = catalog.get(entry["jewelry_id"])
        if not piece:
            continue
        qty = int(entry.get("quantity", 1))
        line_total = round(float(piece["price"]) * qty, 2)
        subtotal += line_total
        hydrated.append(
            {
                "jewelry": piece,
                "quantity": qty,
                "line_total": line_total,
            }
        )
    return hydrated, round(subtotal, 2)


def calculate_order_totals(subtotal, apply_coupon_eligible):
    """Compute 10% quiz coupon discount and 3% jewelry GST accurately."""
    sub_dec = to_decimal(subtotal)
    discount_percent = 10 if apply_coupon_eligible else 0
    discount_dec = (
        (sub_dec * Decimal("0.10")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if apply_coupon_eligible
        else Decimal("0.00")
    )
    taxable_dec = sub_dec - discount_dec
    gst_dec = (taxable_dec * Decimal("0.03")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    total_dec = taxable_dec + gst_dec
    return {
        "subtotal": sub_dec,
        "discount_percent": discount_percent,
        "discount_amount": discount_dec,
        "gst_amount": gst_dec,
        "total_amount": total_dec,
    }


# ------------------------------------------------------------------------------
# Context Processor & Global Error Handling
# ------------------------------------------------------------------------------
@app.context_processor
def inject_navigation_state():
    """Make current user, wishlist IDs, and cart count available in all templates."""
    user_id = session.get("user_id")
    current_user = None
    wishlist_ids = []
    cart_count = 0

    if user_id:
        try:
            current_user = get_user(user_id)
            if current_user:
                wishlist_ids = get_wishlist_ids(user_id)
                cart_entries = get_cart_entries(user_id)
                cart_count = sum(int(e.get("quantity", 1)) for e in cart_entries)
            else:
                session.clear()
        except (ClientError, BotoCoreError) as exc:
            logger.error("DynamoDB context load failed: %s", exc)

    return {
        "current_user": current_user,
        "wishlist_ids": wishlist_ids,
        "wishlist_count": len(wishlist_ids),
        "cart_count": cart_count,
        "storage_mode": "Demo In-Memory" if DEMO_MODE else "Amazon DynamoDB",
        "aws_region": AWS_REGION,
    }


@app.errorhandler(ClientError)
def handle_aws_client_error(exc):
    code = exc.response.get("Error", {}).get("Code", "AWSClientError")
    msg = exc.response.get("Error", {}).get("Message", str(exc))
    logger.error("AWS ClientError (%s): %s", code, msg)
    if is_json_request():
        return jsonify({"ok": False, "error": f"AWS Error ({code}): {msg}"}), 500
    flash(
        f"AWS Service Error ({code}): Please verify DynamoDB tables and EC2 IAM Role permissions.",
        "danger",
    )
    return redirect(url_for("index"))


# ------------------------------------------------------------------------------
# Public & Exhibition Routes
# ------------------------------------------------------------------------------
@app.route("/")
def index():
    """Render the Sri Anandha Jewelers bridal exhibition homepage."""
    pieces = list_jewelry()
    featured = [p for p in pieces if p.get("featured")][:6]
    categories = sorted({p["category"] for p in pieces})
    return render_template(
        "index.html",
        featured_pieces=featured,
        categories=categories,
        total_pieces=len(pieces),
    )


@app.route("/collection")
def collection():
    """Filterable and searchable South Indian wedding jewelry catalog."""
    pieces = list_jewelry()
    selected_category = request.args.get("category", "All").strip()
    selected_style = request.args.get("style", "All").strip()
    search_query = request.args.get("q", "").strip().lower()
    sort_by = request.args.get("sort", "featured").strip()

    categories = ["All"] + sorted({p["category"] for p in pieces})
    styles = ["All"] + sorted({p["craft_style"] for p in pieces})

    filtered = []
    for piece in pieces:
        if selected_category != "All" and piece["category"] != selected_category:
            continue
        if selected_style != "All" and piece["craft_style"] != selected_style:
            continue
        if search_query:
            haystack = (
                f"{piece['name']} {piece['category']} {piece['craft_style']} "
                f"{piece['description']} {piece['occasion']}"
            ).lower()
            if search_query not in haystack:
                continue
        filtered.append(piece)

    if sort_by == "price_asc":
        filtered.sort(key=lambda x: float(x["price"]))
    elif sort_by == "price_desc":
        filtered.sort(key=lambda x: float(x["price"]), reverse=True)
    elif sort_by == "weight_desc":
        filtered.sort(key=lambda x: float(x["weight_grams"]), reverse=True)
    else:
        filtered.sort(key=lambda x: (not bool(x.get("featured")), x["jewelry_id"]))

    return render_template(
        "collection.html",
        pieces=filtered,
        categories=categories,
        styles=styles,
        selected_category=selected_category,
        selected_style=selected_style,
        search_query=request.args.get("q", ""),
        sort_by=sort_by,
    )


@app.route("/jewelry/<jewelry_id>")
def jewelry_detail(jewelry_id):
    """Show full specifications and heritage story for a single jewelry piece."""
    piece = get_jewelry(jewelry_id)
    if not piece:
        flash("That jewelry piece could not be found in our exhibition.", "warning")
        return redirect(url_for("collection"))

    all_pieces = list_jewelry()
    related = [
        p
        for p in all_pieces
        if p["jewelry_id"] != jewelry_id
        and (p["category"] == piece["category"] or p["craft_style"] == piece["craft_style"])
    ][:3]
    return render_template(
        "jewelry_detail.html",
        piece=piece,
        related_pieces=related,
    )


# ------------------------------------------------------------------------------
# Authentication Routes (Register, Login, Logout)
# ------------------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password:
            flash("Full name, email address, and password are required.", "danger")
            return render_template("register.html")
        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html")
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if get_user(email):
            flash("An account with that email already exists. Please log in.", "warning")
            return redirect(url_for("login"))

        new_user = {
            "user_id": email,
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "password_hash": generate_password_hash(password),
            "created_at": utc_now_iso(),
            "quiz_passed": False,
            "quiz_score": 0,
            "quiz_attempts": 0,
            "coupon_code": "",
            "coupon_discount_percent": 0,
            "coupon_status": "NONE",
        }
        try:
            create_user(new_user)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                flash("That email is already registered.", "warning")
                return redirect(url_for("login"))
            raise

        session["user_id"] = email
        publish_sns_notification(
            subject="Welcome to Sri Anandha Jewelers",
            message=(
                f"Namaskaram {full_name},\n\n"
                f"Welcome to Sri Anandha Jewelers! Your bridal exhibition account ({email}) "
                f"is ready.\nTake our Traditional Jewelry Quiz anytime to earn a 10% wedding discount coupon."
            ),
        )
        flash(
            f"Welcome to Sri Anandha Jewelers, {full_name}! Take the Heritage Quiz to earn 10% off.",
            "success",
        )
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_user(email)

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("login.html")

        session["user_id"] = user["user_id"]
        flash(f"Welcome back, {user['full_name']}!", "success")
        next_url = request.args.get("next") or url_for("dashboard")
        return redirect(next_url)

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out securely.", "info")
    return redirect(url_for("index"))


# ------------------------------------------------------------------------------
# Wishlist Routes (Protected)
# ------------------------------------------------------------------------------
@app.route("/wishlist")
@login_required
def wishlist():
    user_id = session["user_id"]
    ids = set(get_wishlist_ids(user_id))
    catalog = list_jewelry()
    items = [p for p in catalog if p["jewelry_id"] in ids]
    return render_template("wishlist.html", items=items)


@app.route("/wishlist/add/<jewelry_id>", methods=["POST"])
@login_required
def wishlist_add(jewelry_id):
    piece = get_jewelry(jewelry_id)
    if not piece:
        if is_json_request():
            return jsonify({"ok": False, "error": "Jewelry item not found."}), 404
        flash("Jewelry piece not found.", "warning")
        return redirect(url_for("collection"))

    user_id = session["user_id"]
    add_to_wishlist(user_id, jewelry_id)
    count = len(get_wishlist_ids(user_id))
    if is_json_request():
        return jsonify(
            {
                "ok": True,
                "message": f"Saved '{piece['name']}' to your Wishlist.",
                "wishlist_count": count,
            }
        )
    flash(f"Saved '{piece['name']}' to your Wishlist.", "success")
    return redirect(request.referrer or url_for("wishlist"))


@app.route("/wishlist/remove/<jewelry_id>", methods=["POST"])
@login_required
def wishlist_remove(jewelry_id):
    user_id = session["user_id"]
    remove_from_wishlist(user_id, jewelry_id)
    count = len(get_wishlist_ids(user_id))
    if is_json_request():
        return jsonify(
            {
                "ok": True,
                "message": "Removed item from your Wishlist.",
                "wishlist_count": count,
            }
        )
    flash("Removed item from your Wishlist.", "info")
    return redirect(request.referrer or url_for("wishlist"))


@app.route("/wishlist/move-to-cart/<jewelry_id>", methods=["POST"])
@login_required
def wishlist_move_to_cart(jewelry_id):
    piece = get_jewelry(jewelry_id)
    if not piece or int(piece.get("stock", 0)) <= 0:
        flash("This jewelry piece is currently out of stock.", "warning")
        return redirect(url_for("wishlist"))

    user_id = session["user_id"]
    entries = {e["jewelry_id"]: int(e.get("quantity", 1)) for e in get_cart_entries(user_id)}
    new_qty = min(int(piece["stock"]), entries.get(jewelry_id, 0) + 1)
    set_cart_quantity(user_id, jewelry_id, new_qty)
    remove_from_wishlist(user_id, jewelry_id)
    flash(f"Moved '{piece['name']}' from Wishlist to your Shopping Cart.", "success")
    return redirect(url_for("cart"))


# ------------------------------------------------------------------------------
# Shopping Cart Routes (Protected)
# ------------------------------------------------------------------------------
@app.route("/cart")
@login_required
def cart():
    user_id = session["user_id"]
    user = get_user(user_id)
    items, subtotal = build_hydrated_cart(user_id)
    has_active_coupon = bool(user and user.get("coupon_status") == "ACTIVE")
    totals = calculate_order_totals(subtotal, has_active_coupon)
    return render_template(
        "cart.html",
        cart_items=items,
        has_active_coupon=has_active_coupon,
        totals={k: to_native(v) for k, v in totals.items()},
    )


@app.route("/cart/add/<jewelry_id>", methods=["POST"])
@login_required
def cart_add(jewelry_id):
    piece = get_jewelry(jewelry_id)
    if not piece:
        if is_json_request():
            return jsonify({"ok": False, "error": "Jewelry piece not found."}), 404
        flash("Jewelry piece not found.", "warning")
        return redirect(url_for("collection"))

    stock = int(piece.get("stock", 0))
    if stock <= 0:
        if is_json_request():
            return jsonify({"ok": False, "error": "This piece is out of stock."}), 400
        flash("This piece is currently out of stock.", "warning")
        return redirect(request.referrer or url_for("collection"))

    requested_qty = request.form.get("quantity", type=int) or (
        request.get_json(silent=True) or {}
    ).get("quantity", 1)
    requested_qty = max(1, int(requested_qty))

    user_id = session["user_id"]
    existing = {e["jewelry_id"]: int(e.get("quantity", 1)) for e in get_cart_entries(user_id)}
    new_qty = min(stock, existing.get(jewelry_id, 0) + requested_qty)
    set_cart_quantity(user_id, jewelry_id, new_qty)

    total_count = sum(int(e.get("quantity", 1)) for e in get_cart_entries(user_id))
    if is_json_request():
        return jsonify(
            {
                "ok": True,
                "message": f"Added '{piece['name']}' to your Shopping Cart.",
                "cart_count": total_count,
            }
        )
    flash(f"Added '{piece['name']}' to your Shopping Cart.", "success")
    return redirect(request.referrer or url_for("cart"))


@app.route("/cart/update/<jewelry_id>", methods=["POST"])
@login_required
def cart_update(jewelry_id):
    user_id = session["user_id"]
    qty = request.form.get("quantity", type=int, default=1)
    piece = get_jewelry(jewelry_id)
    if qty <= 0 or not piece:
        remove_from_cart(user_id, jewelry_id)
        flash("Removed item from your Shopping Cart.", "info")
    else:
        capped_qty = min(int(piece.get("stock", 1)), qty)
        set_cart_quantity(user_id, jewelry_id, capped_qty)
        flash(f"Updated quantity for '{piece['name']}' to {capped_qty}.", "success")
    return redirect(url_for("cart"))


@app.route("/cart/remove/<jewelry_id>", methods=["POST"])
@login_required
def cart_remove(jewelry_id):
    user_id = session["user_id"]
    remove_from_cart(user_id, jewelry_id)
    flash("Removed item from your Shopping Cart.", "info")
    return redirect(url_for("cart"))


# ------------------------------------------------------------------------------
# Traditional Jewelry Quiz & 10% Coupon Reward (Protected)
# ------------------------------------------------------------------------------
@app.route("/quiz", methods=["GET", "POST"])
@login_required
def quiz():
    user_id = session["user_id"]
    user = get_user(user_id)
    result = None

    if request.method == "POST":
        score = 0
        review = []
        for idx, q in enumerate(QUIZ_QUESTIONS):
            chosen_raw = request.form.get(q["id"])
            chosen = int(chosen_raw) if chosen_raw is not None and chosen_raw.isdigit() else -1
            is_correct = chosen == q["answer"]
            if is_correct:
                score += 1
            review.append(
                {
                    "number": idx + 1,
                    "question": q["question"],
                    "chosen": chosen,
                    "chosen_text": q["options"][chosen] if 0 <= chosen < len(q["options"]) else "Not answered",
                    "correct_text": q["options"][q["answer"]],
                    "is_correct": is_correct,
                    "explanation": q["explanation"],
                }
            )

        passed = score >= QUIZ_PASS_THRESHOLD
        generated_code = f"ANANDHA10-{uuid.uuid4().hex[:4].upper()}"
        update_user_quiz_coupon(user_id, score, passed, generated_code)
        user = get_user(user_id)

        sns_status = None
        if passed:
            coupon_code = user.get("coupon_code", generated_code)
            sns_status = publish_sns_notification(
                subject="Sri Anandha Jewelers - 10% Wedding Coupon Unlocked!",
                message=(
                    f"Congratulations {user['full_name']}!\n\n"
                    f"You scored {score}/{len(QUIZ_QUESTIONS)} on the South Indian Bridal Jewelry Quiz.\n"
                    f"Your 10% Discount Coupon Code: {coupon_code}\n"
                    f"Status: {user.get('coupon_status', 'ACTIVE')}\n\n"
                    f"Apply this code at checkout or view it anytime on your User Dashboard."
                ),
            )
            flash(
                f"Bravo! You scored {score}/{len(QUIZ_QUESTIONS)} and unlocked your 10% coupon ({coupon_code})!",
                "success",
            )
        else:
            flash(
                f"You scored {score}/{len(QUIZ_QUESTIONS)}. Score at least {QUIZ_PASS_THRESHOLD}/{len(QUIZ_QUESTIONS)} to unlock the 10% coupon—try again!",
                "warning",
            )

        result = {
            "score": score,
            "total": len(QUIZ_QUESTIONS),
            "passed": passed,
            "review": review,
            "sns_status": sns_status,
        }

    return render_template(
        "quiz.html",
        questions=QUIZ_QUESTIONS,
        pass_threshold=QUIZ_PASS_THRESHOLD,
        user=user,
        result=result,
    )


# ------------------------------------------------------------------------------
# User Dashboard (Protected)
# ------------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    user = get_user(user_id)
    orders = list_user_orders(user_id)
    return render_template(
        "dashboard.html",
        user=user,
        orders=orders,
        total_questions=len(QUIZ_QUESTIONS),
    )


# ------------------------------------------------------------------------------
# Checkout & Order Confirmation Routes (Protected)
# ------------------------------------------------------------------------------
@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    user_id = session["user_id"]
    user = get_user(user_id)
    cart_items, subtotal = build_hydrated_cart(user_id)

    if not cart_items:
        flash("Your Shopping Cart is empty. Explore our bridal collection first.", "info")
        return redirect(url_for("collection"))

    has_active_coupon = bool(user and user.get("coupon_status") == "ACTIVE")
    user_coupon_code = user.get("coupon_code", "") if user else ""

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        phone = request.form.get("phone", "").strip()
        shipping_address = request.form.get("shipping_address", "").strip()
        city = request.form.get("city", "").strip()
        state = request.form.get("state", "").strip()
        pincode = request.form.get("pincode", "").strip()
        payment_method = request.form.get("payment_method", "UPI / NetBanking").strip()
        entered_coupon = request.form.get("coupon_code", "").strip().upper()
        use_saved_coupon = request.form.get("apply_coupon") == "on"

        if not all([customer_name, phone, shipping_address, city, state, pincode]):
            flash("Please complete all delivery address fields.", "danger")
            totals = calculate_order_totals(subtotal, has_active_coupon)
            return render_template(
                "checkout.html",
                user=user,
                cart_items=cart_items,
                has_active_coupon=has_active_coupon,
                totals={k: to_native(v) for k, v in totals.items()},
            )

        # Server-side coupon verification against DynamoDB user profile
        coupon_applied = False
        applied_code = ""
        if entered_coupon or use_saved_coupon:
            candidate_code = entered_coupon or user_coupon_code
            if has_active_coupon and candidate_code == user_coupon_code:
                coupon_applied = True
                applied_code = user_coupon_code
            else:
                flash(
                    "Invalid or already-used coupon code. Proceeding without coupon discount.",
                    "warning",
                )

        totals = calculate_order_totals(subtotal, coupon_applied)
        order_id = f"SAJ-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        order_items_payload = []
        for row in cart_items:
            p = row["jewelry"]
            order_items_payload.append(
                {
                    "jewelry_id": p["jewelry_id"],
                    "name": p["name"],
                    "category": p["category"],
                    "purity": p["purity"],
                    "unit_price": to_decimal(p["price"]),
                    "quantity": int(row["quantity"]),
                    "line_total": to_decimal(row["line_total"]),
                }
            )

        order_record = {
            "order_id": order_id,
            "user_id": user_id,
            "customer_name": customer_name,
            "phone": phone,
            "shipping_address": shipping_address,
            "city": city,
            "state": state,
            "pincode": pincode,
            "payment_method": payment_method,
            "items": order_items_payload,
            "subtotal": totals["subtotal"],
            "discount_percent": totals["discount_percent"],
            "discount_amount": totals["discount_amount"],
            "coupon_code": applied_code,
            "gst_amount": totals["gst_amount"],
            "total_amount": totals["total_amount"],
            "status": "Confirmed - Insured Bridal Dispatch",
            "created_at": utc_now_iso(),
        }

        create_order(order_record)
        for row in cart_items:
            decrement_jewelry_stock(row["jewelry"]["jewelry_id"], row["quantity"])
        if coupon_applied:
            mark_coupon_used(user_id)
        clear_cart(user_id)

        sns_result = publish_sns_notification(
            subject=f"Order Confirmed: {order_id} - Sri Anandha Jewelers",
            message=(
                f"Namaskaram {customer_name},\n\n"
                f"Your bridal jewelry order {order_id} has been confirmed!\n"
                f"Items: {len(order_items_payload)}\n"
                f"Subtotal: {format_inr(totals['subtotal'])}\n"
                f"Quiz Coupon Discount ({applied_code or 'None'}): -{format_inr(totals['discount_amount'])}\n"
                f"GST (3%): {format_inr(totals['gst_amount'])}\n"
                f"Total Paid: {format_inr(totals['total_amount'])}\n\n"
                f"Delivery To: {shipping_address}, {city}, {state} - {pincode}\n"
                f"Thank you for choosing Sri Anandha Jewelers."
            ),
        )
        session["last_sns_status"] = sns_result.get("sent", False)
        flash(f"Order {order_id} placed successfully!", "success")
        return redirect(url_for("order_confirmation", order_id=order_id))

    totals = calculate_order_totals(subtotal, has_active_coupon)
    return render_template(
        "checkout.html",
        user=user,
        cart_items=cart_items,
        has_active_coupon=has_active_coupon,
        totals={k: to_native(v) for k, v in totals.items()},
    )


@app.route("/order/<order_id>")
@login_required
def order_confirmation(order_id):
    user_id = session["user_id"]
    order = get_order(order_id)
    if not order or order.get("user_id") != user_id:
        flash("Order not found or you are not authorized to view it.", "danger")
        return redirect(url_for("dashboard"))

    sns_sent = session.pop("last_sns_status", False)
    return render_template(
        "order_confirmation.html",
        order=order,
        sns_sent=sns_sent,
    )


# ------------------------------------------------------------------------------
# Health Check Endpoint (For EC2 / Load Balancer Verification)
# ------------------------------------------------------------------------------
@app.route("/health")
def health():
    dynamodb_ok = DEMO_MODE
    detail = "Demo mode active"
    if not DEMO_MODE:
        try:
            jewelry_table.scan(Limit=1)
            dynamodb_ok = True
            detail = "Connected to Amazon DynamoDB via boto3"
        except (ClientError, BotoCoreError) as exc:
            detail = str(exc)

    status_code = 200 if dynamodb_ok else 503
    return (
        jsonify(
            {
                "status": "healthy" if dynamodb_ok else "degraded",
                "service": "Sri Anandha Jewelers",
                "aws_region": AWS_REGION,
                "storage_mode": "demo" if DEMO_MODE else "dynamodb",
                "dynamodb_reachable": dynamodb_ok,
                "sns_configured": bool(SNS_TOPIC_ARN),
                "detail": detail,
            }
        ),
        status_code,
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)

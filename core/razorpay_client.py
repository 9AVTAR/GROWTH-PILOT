"""Razorpay test-mode wrapper. Falls back to a deterministic MOCK when no keys / DEMO_MODE."""
import os
import time
import uuid

try:
    import razorpay
except ImportError:
    razorpay = None


class RazorpayClient:
    def __init__(self, key_id: str = "", key_secret: str = "", demo_mode: bool = True):
        self.key_id = key_id
        self.key_secret = key_secret
        self.demo_mode = demo_mode or not (key_id and key_secret) or razorpay is None
        self.client = None
        if not self.demo_mode:
            self.client = razorpay.Client(auth=(key_id, key_secret))

    @property
    def mode(self):
        return "MOCK / DEMO" if self.demo_mode else "LIVE TEST-MODE (Razorpay)"

    # ---------- Orders ----------
    def create_order(self, amount_rupees: int, receipt: str, notes: dict = None):
        amount_paise = int(amount_rupees * 100)
        if self.demo_mode:
            return {
                "id": f"order_MOCK{uuid.uuid4().hex[:12]}",
                "entity": "order",
                "amount": amount_paise,
                "amount_paid": 0,
                "amount_due": amount_paise,
                "currency": "INR",
                "receipt": receipt,
                "status": "created",
                "notes": notes or {},
                "created_at": int(time.time()),
            }
        return self.client.order.create({
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt[:40],
            "notes": notes or {},
        })

    # ---------- Payment Links ----------
    def create_payment_link(self, amount_rupees: int, description: str,
                            customer: dict, reference_id: str, notes: dict = None):
        amount_paise = int(amount_rupees * 100)
        if self.demo_mode:
            plink_id = f"plink_MOCK{uuid.uuid4().hex[:10]}"
            return {
                "id": plink_id,
                "amount": amount_paise,
                "currency": "INR",
                "description": description,
                "reference_id": reference_id,
                "customer": customer,
                "status": "created",
                "short_url": f"https://rzp.io/i/{uuid.uuid4().hex[:8]}",
                "notes": notes or {},
                "created_at": int(time.time()),
            }
        return self.client.payment_link.create({
            "amount": amount_paise,
            "currency": "INR",
            "description": description[:2048],
            "reference_id": reference_id[:40],
            "customer": customer,
            "notify": {"sms": False, "email": False},
            "reminder_enable": True,
            "notes": notes or {},
        })

    # ---------- Health check ----------
    def ping(self):
        if self.demo_mode:
            return True, "Running in MOCK mode (no real API calls)."
        try:
            self.client.order.all({"count": 1})
            return True, "Connected to Razorpay test-mode."
        except Exception as e:
            return False, f"Razorpay auth/connection failed: {e}"

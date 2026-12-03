"""What each notification says, in Arabic and English. `{placeholders}` come from the event."""

TEMPLATES: dict[str, dict[str, str]] = {
    "invoice_issued": {
        "title_ar": "فاتورة جديدة {number}", "title_en": "New invoice {number}",
        "body_ar": "صدرت لك فاتورة بقيمة {total} {currency}، تستحق في {due_date}.",
        "body_en": "An invoice of {total} {currency} was issued to you, due on {due_date}.",
        "link": "/account/invoices/{invoice_id}",
    },
    "invoice_overdue": {
        "title_ar": "فاتورة متأخرة {number}", "title_en": "Overdue invoice {number}",
        "body_ar": "الفاتورة {number} تجاوزت موعدها ({due_date}). المتبقي {balance} {currency}.",
        "body_en": "Invoice {number} is past its due date ({due_date}). {balance} {currency} is still owed.",
        "link": "/account/invoices/{invoice_id}",
    },
    "installment_reminder": {
        "title_ar": "تذكير بقسط قادم", "title_en": "Installment reminder",
        "body_ar": "قسطك بقيمة {balance} {currency} يستحق في {due_date}.",
        "body_en": "Your installment of {balance} {currency} is due on {due_date}.",
        "link": "/account/invoices/{invoice_id}",
    },
    "payment_received": {
        "title_ar": "وصلتنا دفعتك", "title_en": "Payment received",
        "body_ar": "شكراً لك! سُددت الفاتورة بالكامل ({total} {currency}).",
        "body_en": "Thank you! Your invoice is paid in full ({total} {currency}).",
        "link": "/account/invoices/{invoice_id}",
    },
    "reservation_confirmed": {
        "title_ar": "تم حجز السيارة لك", "title_en": "Car reserved for you",
        "body_ar": "السيارة محجوزة لك حتى {expires_at}. زُرنا لإتمام الشراء.",
        "body_en": "The car is held for you until {expires_at}. Visit us to complete the purchase.",
        "link": "/account/reservations",
    },
    "contract_ready": {
        "title_ar": "عقد الشراء جاهز للتوقيع", "title_en": "Your contract is ready to sign",
        "body_ar": "راجع عقد الشراء ووقّعه من حسابك. المبلغ النهائي {final_amount} {currency}.",
        "body_en": "Review and sign your purchase contract in your account. Final amount {final_amount} {currency}.",
        "link": "/account/deals/{deal_id}",
    },
    "deal_paid": {
        "title_ar": "مبروك سيارتك الجديدة!", "title_en": "Congratulations on your new car!",
        "body_ar": "اكتمل الدفع. سنتواصل معك لموعد التسليم.",
        "body_en": "The payment is complete. We will contact you to arrange the handover.",
        "link": "/account/deals/{deal_id}",
    },
    "test_drive_confirmed": {
        "title_ar": "تأكيد تجربة القيادة", "title_en": "Test drive confirmed",
        "body_ar": "موعد تجربة القيادة: {starts_at}. أحضر رخصة القيادة.",
        "body_en": "Your test drive is on {starts_at}. Please bring your driving license.",
        "link": "/account/test-drives",
    },
    "wishlist_price_drop": {
        "title_ar": "انخفض سعر سيارة في مفضلتك", "title_en": "A car on your wishlist got cheaper",
        "body_ar": "السعر الآن {new_price} {currency} بدلاً من {old_price}.",
        "body_en": "It now costs {new_price} {currency} instead of {old_price}.",
        "link": "/cars/{vehicle_id}",
    },
    "booking_confirmed": {
        "title_ar": "تأكيد حجز الإيجار", "title_en": "Rental booking confirmed",
        "body_ar": "حجزك مؤكد. الاستلام في {pickup_at}. أحضر رخصة القيادة ومبلغ التأمين.",
        "body_en": "Your booking is confirmed. Pickup on {pickup_at}. Bring your driving license and the deposit.",
        "link": "/account/rentals",
    },
    "rental_returned": {
        "title_ar": "شكراً لإرجاع السيارة", "title_en": "Thanks for returning the car",
        "body_ar": "استلمنا السيارة. الرسوم الإضافية: {charges_total} {currency}. يُعاد باقي التأمين تلقائياً.",
        "body_en": "We have the car back. Extra charges: {charges_total} {currency}. The rest of the deposit "
                   "is returned automatically.",
        "link": "/account/rentals",
    },
    "purchase_offer": {
        "title_ar": "عرض لشراء سيارتك", "title_en": "An offer for your car",
        "body_ar": "نعرض {amount} {currency} لسيارتك، صالح حتى {expires_at}. اقبله أو ارفضه من حسابك.",
        "body_en": "We offer {amount} {currency} for your car, valid until {expires_at}. Accept or decline it in "
                   "your account.",
        "link": "/account/sell/{request_id}",
    },
}

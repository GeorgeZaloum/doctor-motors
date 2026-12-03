from django.urls import path

from . import views

urlpatterns = [
    path("me/invoices/", views.MyInvoiceListView.as_view(), name="billing-my-invoices"),
    path("me/invoices/<int:invoice_id>/", views.MyInvoiceDetailView.as_view(), name="billing-my-invoice"),
    path("me/invoices/<int:invoice_id>/checkout/", views.MyCheckoutView.as_view(), name="billing-my-checkout"),
    path("me/payments/", views.MyPaymentListView.as_view(), name="billing-my-payments"),
    path("me/payments/<int:payment_id>/", views.MyPaymentDetailView.as_view(), name="billing-my-payment"),
    path("me/payments/<int:payment_id>/confirm/", views.MyPaymentConfirmView.as_view(), name="billing-my-confirm"),
    path("me/payments/<int:payment_id>/cancel/", views.MyPaymentCancelView.as_view(), name="billing-my-cancel"),
    path("me/installment-plans/", views.MyPlanListView.as_view(), name="billing-my-plans"),
    path("installment-preview/", views.PlanPreviewView.as_view(), name="billing-plan-preview"),
    path("webhooks/payments/", views.PaymentWebhookView.as_view(), name="billing-webhook"),
    path("invoices/", views.InvoiceListView.as_view(), name="billing-invoices"),
    path("invoices/<int:invoice_id>/", views.InvoiceDetailView.as_view(), name="billing-invoice"),
    path("invoices/<int:invoice_id>/void/", views.InvoiceVoidView.as_view(), name="billing-invoice-void"),
    path("invoices/<int:invoice_id>/payments/", views.BranchPaymentView.as_view(), name="billing-branch-payment"),
    path("payments/", views.PaymentListView.as_view(), name="billing-payments"),
    path("payments/<int:payment_id>/refund/", views.RefundView.as_view(), name="billing-refund"),
    path("installment-plans/", views.PlanListView.as_view(), name="billing-plans"),
    path("payables/", views.PayableListView.as_view(), name="billing-payables"),
    path("payables/<int:payable_id>/pay/", views.PayablePayView.as_view(), name="billing-payable-pay"),
    path("ledger/trial-balance/", views.TrialBalanceView.as_view(), name="billing-trial-balance"),
    path("reports/daily-cash/", views.DailyCashView.as_view(), name="billing-daily-cash"),
]

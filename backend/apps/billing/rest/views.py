"""Billing over HTTP. Customers see and pay only their own invoices; staff see what their role covers."""
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from shared.context import get_context
from shared.pagination import paginated_response
from shared.permissions import roles
from shared.responses import created, ok
from shared.roles import Role

from ..services import installments, invoices, ledger, online_payments, payables, payments, refunds
from . import serializers as s

SeesBilling = roles(Role.SYSTEM_ADMIN, Role.ACCOUNTANT, Role.SALES_MANAGER, Role.RENTAL_MANAGER)
HandlesMoney = roles(Role.SYSTEM_ADMIN, Role.ACCOUNTANT)


# ---- customer: the personal payment archive -------------------------------------------------------------
class MyInvoiceListView(APIView):
    @extend_schema(parameters=[s.MyInvoiceFilterSerializer], responses=s.InvoiceSummarySerializer(many=True))
    def get(self, request):
        filters = s.MyInvoiceFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = invoices.customer_invoices(customer_user_id=get_context(request).user_id, **filters.validated_data)
        return paginated_response(self, request, rows, s.InvoiceSummarySerializer)


class MyInvoiceDetailView(APIView):
    @extend_schema(responses=s.InvoiceDetailSerializer)
    def get(self, request, invoice_id: int):
        invoice = invoices.get_for_customer(customer_user_id=get_context(request).user_id, invoice_id=invoice_id)
        return ok(s.InvoiceDetailSerializer(invoice).data)


class MyCheckoutView(APIView):
    @extend_schema(request=s.CheckoutRequestSerializer, responses=s.PaymentSerializer)
    def post(self, request, invoice_id: int):
        data = s.CheckoutRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment = online_payments.start_checkout(customer_user_id=get_context(request).user_id, invoice_id=invoice_id,
                                                 **data.validated_data)
        return created(s.PaymentSerializer(payment).data)


class MyPaymentListView(APIView):
    @extend_schema(responses=s.PaymentSerializer(many=True))
    def get(self, request):
        rows = payments.customer_payments(customer_user_id=get_context(request).user_id)
        return paginated_response(self, request, rows, s.PaymentSerializer)


class MyPaymentDetailView(APIView):
    """Also the receipt: number, amount, method, date."""

    @extend_schema(responses=s.PaymentSerializer)
    def get(self, request, payment_id: int):
        payment = payments.customer_payment(customer_user_id=get_context(request).user_id, payment_id=payment_id)
        return ok(s.PaymentSerializer(payment).data)


class MyPaymentConfirmView(APIView):
    @extend_schema(request=None, responses=s.PaymentSerializer)
    def post(self, request, payment_id: int):
        payment = online_payments.confirm_checkout(customer_user_id=get_context(request).user_id, payment_id=payment_id)
        return ok(s.PaymentSerializer(payment).data)


class MyPaymentCancelView(APIView):
    @extend_schema(request=None, responses=s.PaymentSerializer)
    def post(self, request, payment_id: int):
        payment = online_payments.cancel_checkout(customer_user_id=get_context(request).user_id, payment_id=payment_id)
        return ok(s.PaymentSerializer(payment).data)


class MyPlanListView(APIView):
    @extend_schema(responses=s.PlanSerializer(many=True))
    def get(self, request):
        return ok(s.PlanSerializer(installments.customer_plans(customer_user_id=get_context(request).user_id),
                                   many=True).data)


class PlanPreviewView(APIView):
    """Anyone may see what an installment plan would look like (the website's finance calculator)."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(request=s.PlanPreviewRequestSerializer, responses=s.SchedulePreviewSerializer)
    def post(self, request):
        data = s.PlanPreviewRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = installments.preview(**data.validated_data)
        rows = [{"due_date": d, "principal": p, "interest": i} for d, p, i in result.installments]
        return ok(s.SchedulePreviewSerializer({"financed": result.financed, "total_interest": result.total_interest,
                                               "monthly_amount": result.monthly_amount, "installments": rows}).data)


class PaymentWebhookView(APIView):
    """Signed notifications from the payment provider. No session: the signature is the authentication."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(request=None, responses={200: None})
    def post(self, request):
        online_payments.handle_gateway_notification(payload=request.body,
                                                    signature=request.META.get("HTTP_STRIPE_SIGNATURE", ""))
        return ok({"received": True})


# ---- staff ----------------------------------------------------------------------------------------------
class InvoiceListView(APIView):
    def get_permissions(self):
        return [HandlesMoney()] if self.request.method == "POST" else [SeesBilling()]

    @extend_schema(parameters=[s.InvoiceFilterSerializer], responses=s.InvoiceSummarySerializer(many=True))
    def get(self, request):
        filters = s.InvoiceFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = invoices.staff_invoices(actor=get_context(request), **filters.validated_data)
        return paginated_response(self, request, rows, s.InvoiceSummarySerializer)

    @extend_schema(request=s.ManualInvoiceSerializer, responses=s.InvoiceDetailSerializer)
    def post(self, request):
        data = s.ManualInvoiceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invoice = invoices.issue_manual(actor=get_context(request), **data.validated_data)
        return created(s.InvoiceDetailSerializer(invoices.get_for_staff(actor=get_context(request),
                                                                        invoice_id=invoice.id)).data)


class InvoiceDetailView(APIView):
    permission_classes = [SeesBilling]

    @extend_schema(responses=s.InvoiceDetailSerializer)
    def get(self, request, invoice_id: int):
        return ok(s.InvoiceDetailSerializer(invoices.get_for_staff(actor=get_context(request),
                                                                   invoice_id=invoice_id)).data)


class InvoiceVoidView(APIView):
    permission_classes = [HandlesMoney]

    @extend_schema(request=s.VoidSerializer, responses=s.InvoiceDetailSerializer)
    def post(self, request, invoice_id: int):
        data = s.VoidSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invoices.void(actor=get_context(request), invoice_id=invoice_id, **data.validated_data)
        return ok(s.InvoiceDetailSerializer(invoices.get_for_staff(actor=get_context(request),
                                                                   invoice_id=invoice_id)).data)


class BranchPaymentView(APIView):
    permission_classes = [HandlesMoney]

    @extend_schema(request=s.BranchPaymentSerializer, responses=s.PaymentSerializer)
    def post(self, request, invoice_id: int):
        data = s.BranchPaymentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payment = payments.record_at_branch(actor=get_context(request), invoice_id=invoice_id, **data.validated_data)
        return created(s.PaymentSerializer(payment).data)


class PaymentListView(APIView):
    permission_classes = [SeesBilling]

    @extend_schema(parameters=[s.PaymentFilterSerializer], responses=s.PaymentSerializer(many=True))
    def get(self, request):
        filters = s.PaymentFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = payments.staff_payments(actor=get_context(request), **filters.validated_data)
        return paginated_response(self, request, rows, s.PaymentSerializer)


class RefundView(APIView):
    permission_classes = [HandlesMoney]

    @extend_schema(request=s.RefundRequestSerializer, responses=s.RefundSerializer)
    def post(self, request, payment_id: int):
        data = s.RefundRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        refund = refunds.refund_by_staff(actor=get_context(request), payment_id=payment_id, **data.validated_data)
        return created(s.RefundSerializer(refund).data)


class PlanListView(APIView):
    permission_classes = [SeesBilling]

    @extend_schema(responses=s.PlanSerializer(many=True))
    def get(self, request):
        rows = installments.staff_plans(actor=get_context(request), status=request.query_params.get("status") or None)
        return paginated_response(self, request, rows, s.PlanSerializer)


class PayableListView(APIView):
    permission_classes = [HandlesMoney]

    @extend_schema(parameters=[s.PayableFilterSerializer], responses=s.PayableSerializer(many=True))
    def get(self, request):
        filters = s.PayableFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = payables.listing(actor=get_context(request), **filters.validated_data)
        return paginated_response(self, request, rows, s.PayableSerializer)


class PayablePayView(APIView):
    permission_classes = [HandlesMoney]

    @extend_schema(request=s.PayoutSerializer, responses=s.PayableSerializer)
    def post(self, request, payable_id: int):
        data = s.PayoutSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payable = payables.pay(actor=get_context(request), payable_id=payable_id, **data.validated_data)
        return ok(s.PayableSerializer(payable).data)


class TrialBalanceView(APIView):
    permission_classes = [HandlesMoney]

    @extend_schema(parameters=[s.LedgerFilterSerializer], responses=s.TrialBalanceRowSerializer(many=True))
    def get(self, request):
        filters = s.LedgerFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        context = get_context(request)
        values = dict(filters.validated_data)
        if context.branch_id is not None:
            values["branch_id"] = context.branch_id
        return ok(s.TrialBalanceRowSerializer(ledger.trial_balance(**values), many=True).data)


class DailyCashView(APIView):
    permission_classes = [HandlesMoney]

    @extend_schema(parameters=[s.DailyCashFilterSerializer], responses=s.DailyCashRowSerializer(many=True))
    def get(self, request):
        filters = s.DailyCashFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = payments.daily_cash(actor=get_context(request), **filters.validated_data)
        return ok(s.DailyCashRowSerializer(rows, many=True).data)

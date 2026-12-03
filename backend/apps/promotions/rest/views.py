from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from shared.context import get_context
from shared.pagination import paginated_response
from shared.permissions import roles
from shared.responses import created, no_content, ok
from shared.roles import Role
from shared.throttling import AccountRateThrottle

from ..services import loyalty, offers, pricing, referrals
from . import serializers as s

RunsOffers = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER)
AdjustsPoints = roles(Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER)


class PublicOffersView(APIView):
    """Offers running now, for the website's offers page."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses=s.CampaignSerializer(many=True))
    def get(self, request):
        usage = request.query_params.get("usage") if request.query_params.get("usage") in ("sale", "rental") else None
        return ok(s.CampaignSerializer(pricing.running_campaigns(usage=usage), many=True).data)


class CouponCheckView(APIView):
    """Throttled per person: codes cannot be guessed by trying them."""

    throttle_classes = [AccountRateThrottle]

    @staticmethod
    def throttle_account(request) -> str:
        return f"coupon:{get_context(request).user_id}"

    @extend_schema(request=s.CouponCheckSerializer, responses=s.CouponCheckResultSerializer)
    def post(self, request):
        data = s.CouponCheckSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = pricing.check_coupon(customer_user_id=get_context(request).user_id, **data.validated_data)
        return ok(s.CouponCheckResultSerializer(result).data)


class MyLoyaltyView(APIView):
    @extend_schema(responses=s.LoyaltySerializer)
    def get(self, request):
        user_id = get_context(request).user_id
        return ok(s.LoyaltySerializer({"balance": loyalty.balance(user_id=user_id), "point_value": settings.LOYALTY_POINT_VALUE,
                                       "entries": loyalty.entries(user_id=user_id)[:50]}).data)


class MyReferralView(APIView):
    @extend_schema(responses=s.ReferralSerializer)
    def get(self, request):
        return ok(referrals.stats(user_id=get_context(request).user_id))


class ClaimReferralView(APIView):
    throttle_classes = [AccountRateThrottle]

    @staticmethod
    def throttle_account(request) -> str:
        return f"referral:{get_context(request).user_id}"

    @extend_schema(request=s.ClaimSerializer, responses={204: None})
    def post(self, request):
        data = s.ClaimSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        referrals.claim(user_id=get_context(request).user_id, **data.validated_data)
        return no_content()


class CampaignListView(APIView):
    permission_classes = [RunsOffers]

    @extend_schema(responses=s.CampaignSerializer(many=True))
    def get(self, request):
        return paginated_response(self, request, offers.campaigns(actor=get_context(request)), s.CampaignSerializer)

    @extend_schema(request=s.CampaignWriteSerializer, responses=s.CampaignSerializer)
    def post(self, request):
        data = s.CampaignWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(s.CampaignSerializer(offers.create_campaign(actor=get_context(request),
                                                                   **data.validated_data)).data)


class CampaignDetailView(APIView):
    permission_classes = [RunsOffers]

    @extend_schema(request=s.CampaignUpdateSerializer, responses=s.CampaignSerializer)
    def patch(self, request, campaign_id: int):
        data = s.CampaignUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        campaign = offers.update_campaign(actor=get_context(request), campaign_id=campaign_id, **data.validated_data)
        return ok(s.CampaignSerializer(campaign).data)


class CampaignRuleListView(APIView):
    permission_classes = [RunsOffers]

    @extend_schema(request=s.RuleWriteSerializer, responses=s.RuleSerializer)
    def post(self, request, campaign_id: int):
        data = s.RuleWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        rule = offers.add_rule(actor=get_context(request), campaign_id=campaign_id, **data.validated_data)
        return created(s.RuleSerializer(rule).data)


class CampaignRuleDetailView(APIView):
    permission_classes = [RunsOffers]

    @extend_schema(responses={204: None})
    def delete(self, request, campaign_id: int, rule_id: int):
        offers.remove_rule(actor=get_context(request), campaign_id=campaign_id, rule_id=rule_id)
        return no_content()


class CouponListView(APIView):
    permission_classes = [RunsOffers]

    @extend_schema(responses=s.CouponSerializer(many=True))
    def get(self, request):
        return paginated_response(self, request, offers.coupons(actor=get_context(request)), s.CouponSerializer)

    @extend_schema(request=s.CouponWriteSerializer, responses=s.CouponSerializer)
    def post(self, request):
        data = s.CouponWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return created(s.CouponSerializer(offers.create_coupon(actor=get_context(request),
                                                               **data.validated_data)).data)


class CouponBatchView(APIView):
    permission_classes = [RunsOffers]

    @extend_schema(request=s.CouponBatchSerializer, responses=s.CouponSerializer(many=True))
    def post(self, request):
        data = s.CouponBatchSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        made = offers.create_coupon_batch(actor=get_context(request), **data.validated_data)
        return created(s.CouponSerializer(made, many=True).data)


class CouponActiveView(APIView):
    permission_classes = [RunsOffers]

    @extend_schema(request=s.ActiveSerializer, responses=s.CouponSerializer)
    def post(self, request, coupon_id: int):
        data = s.ActiveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        coupon = offers.set_coupon_active(actor=get_context(request), coupon_id=coupon_id, **data.validated_data)
        return ok(s.CouponSerializer(coupon).data)


class CouponRedemptionsView(APIView):
    permission_classes = [RunsOffers]

    @extend_schema(responses=s.RedemptionSerializer(many=True))
    def get(self, request, coupon_id: int):
        rows = offers.redemptions(actor=get_context(request), coupon_id=coupon_id)
        return paginated_response(self, request, rows, s.RedemptionSerializer)


class QuotePreviewView(APIView):
    """What a price would become with the running offers - a staff tool (nothing is recorded)."""

    permission_classes = [roles(*[r for r in Role if r is not Role.CUSTOMER and r is not Role.INSPECTOR])]

    @extend_schema(request=s.QuoteRequestSerializer, responses=s.QuoteSerializer)
    def post(self, request):
        data = s.QuoteRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        coupon_code, points = values.pop("coupon_code"), values.pop("loyalty_points")
        result = pricing.quote(pricing.Purchase(**values), coupon_code=coupon_code, loyalty_points=points)
        return ok(s.QuoteSerializer(result).data)


class CustomerLoyaltyView(APIView):
    permission_classes = [AdjustsPoints]

    @extend_schema(responses=s.LoyaltySerializer)
    def get(self, request, user_id: int):
        return ok(s.LoyaltySerializer({"balance": loyalty.balance(user_id=user_id), "point_value": settings.LOYALTY_POINT_VALUE,
                                       "entries": loyalty.entries(user_id=user_id)[:50]}).data)

    @extend_schema(request=s.AdjustSerializer, responses=s.LoyaltySerializer)
    def post(self, request, user_id: int):
        data = s.AdjustSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        holder = loyalty.adjust(actor_id=get_context(request).user_id, user_id=user_id, **data.validated_data)
        return created(s.LoyaltySerializer({"balance": holder.balance, "point_value": settings.LOYALTY_POINT_VALUE,
                                            "entries": loyalty.entries(user_id=user_id)[:50]}).data)

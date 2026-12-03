from django.urls import path

from . import views

urlpatterns = [
    path("offers/", views.PublicOffersView.as_view(), name="promotions-offers"),
    path("coupons/check/", views.CouponCheckView.as_view(), name="promotions-coupon-check"),
    path("me/loyalty/", views.MyLoyaltyView.as_view(), name="promotions-my-loyalty"),
    path("me/referral/", views.MyReferralView.as_view(), name="promotions-my-referral"),
    path("me/referral/claim/", views.ClaimReferralView.as_view(), name="promotions-claim-referral"),
    path("campaigns/", views.CampaignListView.as_view(), name="promotions-campaigns"),
    path("campaigns/<int:campaign_id>/", views.CampaignDetailView.as_view(), name="promotions-campaign"),
    path("campaigns/<int:campaign_id>/rules/", views.CampaignRuleListView.as_view(), name="promotions-rules"),
    path("campaigns/<int:campaign_id>/rules/<int:rule_id>/", views.CampaignRuleDetailView.as_view(),
         name="promotions-rule"),
    path("coupons/", views.CouponListView.as_view(), name="promotions-coupons"),
    path("coupons/batch/", views.CouponBatchView.as_view(), name="promotions-coupon-batch"),
    path("coupons/<int:coupon_id>/active/", views.CouponActiveView.as_view(), name="promotions-coupon-active"),
    path("coupons/<int:coupon_id>/redemptions/", views.CouponRedemptionsView.as_view(),
         name="promotions-coupon-redemptions"),
    path("quote/", views.QuotePreviewView.as_view(), name="promotions-quote"),
    path("loyalty/<int:user_id>/", views.CustomerLoyaltyView.as_view(), name="promotions-customer-loyalty"),
]

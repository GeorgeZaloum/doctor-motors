"""Customer profiles: the person's own (/me/...) and the staff view of any customer."""
import mimetypes

from django.http import FileResponse
from drf_spectacular.utils import extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.views import APIView

from shared.context import get_context
from shared.pagination import paginated_response
from shared.responses import created, no_content, ok

from ..services import customers
from . import serializers as s
from .permissions import CanRegisterCustomers, CanSeeCustomers, CanVerifyLicense


def _file(document) -> FileResponse:
    kind, _ = mimetypes.guess_type(document.file.name)
    response = FileResponse(document.file.open("rb"), content_type=kind or "application/octet-stream",
                            as_attachment=True, filename=f"{document.kind}-{document.id}")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


class MyProfileView(APIView):
    @extend_schema(responses=s.CustomerProfileSerializer)
    def get(self, request):
        return ok(s.CustomerProfileSerializer(customers.profile(user_id=get_context(request).user_id)).data)

    @extend_schema(request=s.CustomerProfileUpdateSerializer, responses=s.CustomerProfileSerializer)
    def patch(self, request):
        data = s.CustomerProfileUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        record = customers.update_own(user_id=get_context(request).user_id, **data.validated_data)
        return ok(s.CustomerProfileSerializer(record).data)


class MyDocumentListView(APIView):
    parser_classes = [MultiPartParser]

    @extend_schema(responses=s.DocumentSerializer(many=True))
    def get(self, request):
        return ok(s.DocumentSerializer(customers.documents(user_id=get_context(request).user_id), many=True).data)

    @extend_schema(request=s.DocumentUploadSerializer, responses=s.DocumentSerializer)
    def post(self, request):
        data = s.DocumentUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        document = customers.add_document(user_id=get_context(request).user_id, kind=data.validated_data["kind"],
                                          upload=data.validated_data["file"])
        return created(s.DocumentSerializer(document).data)


class MyDocumentDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, document_id: int):
        customers.delete_own_document(user_id=get_context(request).user_id, document_id=document_id)
        return no_content()


class MyDocumentFileView(APIView):
    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request, document_id: int):
        return _file(customers.document(user_id=get_context(request).user_id, document_id=document_id))


class CustomerDirectoryView(APIView):
    def get_permissions(self):
        return [CanRegisterCustomers()] if self.request.method == "POST" else [CanSeeCustomers()]

    @extend_schema(request=s.WalkInSerializer, responses=s.WalkInResultSerializer)
    def post(self, request):
        """Register a walk-in customer (the person sets the password from the emailed link)."""
        data = s.WalkInSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user, was_created = customers.register_walk_in(**data.validated_data)
        if was_created:
            return created({"user_id": user.id, "created": True})
        return ok({"user_id": user.id, "created": False})

    @extend_schema(parameters=[s.SearchSerializer], responses=s.CustomerSummarySerializer(many=True))
    def get(self, request):
        filters = s.SearchSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = customers.directory(**filters.validated_data)
        return paginated_response(self, request, rows, s.CustomerSummarySerializer)


class CustomerDetailView(APIView):
    permission_classes = [CanSeeCustomers]

    @extend_schema(responses=s.CustomerSummarySerializer)
    def get(self, request, user_id: int):
        record = customers.customer_profile(user_id=user_id)
        return ok(s.CustomerSummarySerializer(record.user).data)


class CustomerDocumentListView(APIView):
    permission_classes = [CanSeeCustomers]

    @extend_schema(responses=s.DocumentSerializer(many=True))
    def get(self, request, user_id: int):
        return ok(s.DocumentSerializer(customers.customer_documents(user_id=user_id), many=True).data)


class CustomerDocumentFileView(APIView):
    permission_classes = [CanSeeCustomers]

    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request, user_id: int, document_id: int):
        return _file(customers.customer_document(user_id=user_id, document_id=document_id))


class VerifyLicenseView(APIView):
    permission_classes = [CanVerifyLicense]

    @extend_schema(request=None, responses=s.CustomerProfileSerializer)
    def post(self, request, user_id: int):
        record = customers.verify_license(actor_id=get_context(request).user_id, user_id=user_id)
        return ok(s.CustomerProfileSerializer(record).data)

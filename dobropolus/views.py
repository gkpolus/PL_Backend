from django.db import transaction, IntegrityError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from .access import allowed
from .models import Transfer, Receipt, Event
from .validation import Details, check_file

RIGHTS = ("view_transfer","add_transfer","change_transfer","publish_transfer","download_receipt")


class Conflict(APIException):
    status_code = 409
    default_detail = "Данные уже изменены. Обнови список и сверь запись."


def require(user, action):
    if not allowed(user, action):
        raise PermissionDenied("Нет права на это действие.")


def public(t):
    return {"date":t.date.isoformat(), "fund":t.fund, "purpose":t.purpose, "amount":format(t.amount, ".2f")}


def private(t):
    return {**public(t), "id":str(t.pk), "published":t.published,
            "revision":t.revision, "has_receipt":hasattr(t,"receipt")}


def entry(t, user, action):
    Event.objects.create(transfer=t, actor=str(user.pk), revision=t.revision,
                         action=action, snapshot={**private(t), "receipt_digest":getattr(getattr(t,"receipt",None),"digest",None)})


def locked(pk, data):
    t = get_object_or_404(Transfer.objects.select_for_update(), pk=pk)
    if str(data.get("revision")) != str(t.revision):
        raise Conflict()
    return t


class Base(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def check_permissions(self, request):
        super().check_permissions(request)
        if not request.user.is_active:
            raise PermissionDenied()
        require(request.user, "view_transfer")

    def finalize_response(self,*args,**kwargs):
        response = super().finalize_response(*args,**kwargs)
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class Access(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        visible = bool(user.is_active and allowed(user, "view_transfer"))
        return Response({"visible": visible}, headers={"Cache-Control":"private, no-store"})


class Report(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        rows = Transfer.objects.filter(published=True, receipt__isnull=False)
        today = timezone.localdate() if timezone.is_aware(timezone.now()) else timezone.now().date()
        rows = rows.filter(date__lte=today).only("date","fund","amount","purpose")
        return Response([public(t) for t in rows], headers={"Cache-Control":"no-store"})


@transaction.atomic
def write(request, pk=None):
    if set(request.data) - {"date","amount","fund","purpose","revision","receipt"}:
        raise ValidationError("Статус меняется только при отдельном подтверждении.")
    form = Details(data=request.data)
    form.is_valid(raise_exception=True)
    data = dict(form.validated_data)
    data.pop("revision",None)
    t = locked(pk,request.data) if pk else Transfer()
    if t.published:
        raise Conflict("Сначала сними перевод с публикации.")
    if "receipt" in request.data and len(request.FILES.getlist("receipt")) != 1:
        raise ValidationError("Приложи один чек.")
    attachment = check_file(request.FILES["receipt"]) if "receipt" in request.FILES else None
    existing = Transfer.objects.filter(fund__iexact=data["fund"]).exclude(pk=t.pk).first()
    if existing:
        data["fund"] = existing.fund
    for k,v in data.items():
        setattr(t,k,v)
    if pk:
        t.revision += 1
    try:
        t.save()
        if attachment:
            receipt,_ = Receipt.objects.update_or_create(transfer=t, defaults=attachment)
            t.receipt = receipt
    except IntegrityError:
        raise Conflict("Такой чек или перевод уже зарегистрирован. Проверь список.")
    entry(t,request.user,"edit" if pk else "create")
    return Response(private(t), status=200 if pk else 201)


class Register(Base):
    def get(self, request):
        rows = Transfer.objects.select_related("receipt").defer("receipt__content")
        return Response({"rights":[r for r in RIGHTS if allowed(request.user,r)],
                         "items":[private(t) for t in rows]})

    def post(self, request):
        require(request.user,"add_transfer")
        return write(request)


class Edit(Base):
    def patch(self, request, pk):
        require(request.user,"change_transfer")
        return write(request,pk)


class Status(Base):
    @transaction.atomic
    def post(self, request, pk):
        require(request.user,"publish_transfer")
        t = locked(pk, request.data)
        state = request.data.get("published")
        if type(state) is not bool or state == t.published:
            raise ValidationError("Проверь текущее состояние перевода.")
        if state and (not hasattr(t,"receipt") or request.data.get("verified") is not True):
            raise ValidationError("Для публикации нужен чек и подтверждение сверки.")
        t.published = state
        t.revision += 1
        t.save()
        entry(t,request.user,"publish" if state else "withdraw")
        return Response(private(t))


class Download(Base):
    @transaction.atomic
    def get(self, request, pk):
        require(request.user,"download_receipt")
        t = get_object_or_404(Transfer,pk=pk)
        r = get_object_or_404(Receipt,transfer=t)
        entry(t,request.user,"download")
        reply = HttpResponse(bytes(r.content),content_type="application/octet-stream")
        reply["Content-Disposition"] = f'attachment; filename="receipt-{pk}.{r.format}"'
        reply["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return reply


class History(Base):
    def get(self, request, pk):
        t = get_object_or_404(Transfer,pk=pk)
        return Response([{"actor":e.actor,"action":e.action,"revision":e.revision,
                          "created":e.created,"snapshot":{k:v for k,v in e.snapshot.items() if k != "receipt_digest"}}
                         for e in t.events.all()])

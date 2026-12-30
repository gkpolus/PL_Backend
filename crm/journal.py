import uuid
from datetime import datetime, timedelta

from django.utils import timezone
from django.utils.dateparse import parse_datetime

from crm.models import CrmDelivery, CrmJournalSnapshot, ORIGINATOR_ID
from crm.payloads import isoformat

PAGE_SIZE = 100
SNAPSHOT_TTL = timedelta(hours=1)


def _parse_bound(value):
    if not value:
        return None
    value = str(value).replace(' ', '+')
    parsed = parse_datetime(value)
    if parsed is None:
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            return None
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def journal_item(delivery):
    lead_id = delivery.lead_id if delivery.lead_id else None
    delivered_at = isoformat(delivery.delivered_at) if delivery.state == 'done' else None
    return {
        'originator': delivery.originator or ORIGINATOR_ID,
        'origin_id': delivery.origin_id,
        'route': delivery.route,
        'accepted_at': isoformat(delivery.accepted_at),
        'updated_at': isoformat(delivery.updated_at),
        'state': delivery.state,
        'lead_id': lead_id,
        'delivered_at': delivered_at,
        'attempts': delivery.attempts,
        'error_code': delivery.error_code,
    }


def _filtered_queryset(params):
    qs = CrmDelivery.objects.all().order_by('updated_at', 'origin_id')
    updated_from = _parse_bound(params.get('updated_from'))
    updated_to = _parse_bound(params.get('updated_to'))
    accepted_from = _parse_bound(params.get('accepted_from'))
    accepted_to = _parse_bound(params.get('accepted_to'))
    origin_id = (params.get('origin_id') or '').strip()
    originator = (params.get('originator') or '').strip()

    if updated_from:
        qs = qs.filter(updated_at__gte=updated_from)
    if updated_to:
        qs = qs.filter(updated_at__lt=updated_to)
    if accepted_from:
        qs = qs.filter(accepted_at__gte=accepted_from)
    if accepted_to:
        qs = qs.filter(accepted_at__lt=accepted_to)
    if origin_id:
        qs = qs.filter(origin_id=origin_id)
    if originator:
        qs = qs.filter(originator=originator)
    return qs


def build_journal_page(params):
    page = int(params.get('page') or 1)
    if page < 1:
        page = 1
    snapshot_id = (params.get('snapshot_id') or '').strip()
    snapshot = None
    if snapshot_id:
        snapshot = CrmJournalSnapshot.objects.filter(snapshot_id=snapshot_id).first()
        if snapshot and snapshot.generated_at < timezone.now() - SNAPSHOT_TTL:
            snapshot = None

    if snapshot is None:
        qs = _filtered_queryset(params)
        item_ids = list(qs.values_list('id', flat=True))
        snapshot = CrmJournalSnapshot.objects.create(
            snapshot_id=uuid.uuid4().hex,
            generated_at=timezone.now(),
            filters={
                'updated_from': params.get('updated_from'),
                'updated_to': params.get('updated_to'),
                'accepted_from': params.get('accepted_from'),
                'accepted_to': params.get('accepted_to'),
                'origin_id': params.get('origin_id'),
                'originator': params.get('originator'),
            },
            item_ids=item_ids,
            total=len(item_ids),
        )

    start = (page - 1) * PAGE_SIZE
    end = start + PAGE_SIZE
    page_ids = snapshot.item_ids[start:end]
    deliveries = {
        item.id: item
        for item in CrmDelivery.objects.filter(id__in=page_ids)
    }
    items = [journal_item(deliveries[item_id]) for item_id in page_ids if item_id in deliveries]
    next_page = page + 1 if end < snapshot.total else None
    complete = next_page is None
    return {
        'schema_version': 1,
        'snapshot_id': snapshot.snapshot_id,
        'generated_at': isoformat(snapshot.generated_at),
        'total': snapshot.total,
        'page': page,
        'next_page': next_page,
        'complete': complete,
        'items': items,
    }

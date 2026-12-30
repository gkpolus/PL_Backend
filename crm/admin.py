from django.contrib import admin

from crm.models import CrmDelivery, CrmJournalSnapshot


@admin.register(CrmDelivery)
class CrmDeliveryAdmin(admin.ModelAdmin):
    list_display = ('origin_id', 'route', 'state', 'lead_id', 'attempts', 'error_code', 'updated_at')
    search_fields = ('origin_id', 'request_key')
    list_filter = ('state', 'route')
    readonly_fields = [field.name for field in CrmDelivery._meta.fields]


@admin.register(CrmJournalSnapshot)
class CrmJournalSnapshotAdmin(admin.ModelAdmin):
    list_display = ('snapshot_id', 'generated_at', 'total')
    readonly_fields = [field.name for field in CrmJournalSnapshot._meta.fields]

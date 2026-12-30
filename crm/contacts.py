from crm.client import BitrixClient
from crm.exceptions import BitrixError, ContactConflict
from tickets.phone_fields import clean_text, normalize_phone


def _ids(rows):
    result = []
    for row in rows or []:
        try:
            result.append(int(row.get('ID')))
        except (TypeError, ValueError):
            continue
    return result


def find_contacts(phone='', email='', client=None):
    client = client or BitrixClient()
    phone_digits = normalize_phone(phone) if clean_text(phone) else ''
    email_value = clean_text(email).lower()
    phone_ids = []
    email_ids = []

    if phone_digits:
        data = client.call('crm.contact.list', {
            'filter': {'PHONE': phone_digits},
            'select': ['ID', 'NAME', 'LAST_NAME', 'PHONE', 'EMAIL'],
        })
        phone_ids = _ids(data.get('result'))
        if not phone_ids and len(phone_digits) == 11:
            data = client.call('crm.contact.list', {
                'filter': {'PHONE': phone_digits[1:]},
                'select': ['ID'],
            })
            phone_ids = _ids(data.get('result'))

    if email_value:
        data = client.call('crm.contact.list', {
            'filter': {'EMAIL': email_value},
            'select': ['ID', 'NAME', 'LAST_NAME', 'PHONE', 'EMAIL'],
        })
        email_ids = _ids(data.get('result'))

    return phone_ids, email_ids


def resolve_contact(phone='', email='', name='', selected_id=None, client=None):
    client = client or BitrixClient()
    if selected_id:
        return int(selected_id)

    phone_ids, email_ids = find_contacts(phone=phone, email=email, client=client)
    unique_phone = list(dict.fromkeys(phone_ids))
    unique_email = list(dict.fromkeys(email_ids))

    if len(unique_phone) > 1 or len(unique_email) > 1:
        ids = list(dict.fromkeys(unique_phone + unique_email))
        raise ContactConflict(ids, 'CONTACT_MULTIPLE')

    phone_id = unique_phone[0] if unique_phone else None
    email_id = unique_email[0] if unique_email else None
    if phone_id and email_id and phone_id != email_id:
        raise ContactConflict([phone_id, email_id], 'CONTACT_CONFLICT')
    if phone_id or email_id:
        return phone_id or email_id

    if not (clean_text(phone) or clean_text(email)):
        return None

    fields = {}
    display_name = clean_text(name)
    if display_name:
        parts = [part for part in display_name.split(' ') if part]
        if len(parts) >= 2:
            fields['LAST_NAME'] = parts[0]
            fields['NAME'] = parts[1]
            if len(parts) > 2:
                fields['SECOND_NAME'] = ' '.join(parts[2:])
        else:
            fields['NAME'] = display_name
    phone_digits = normalize_phone(phone) if clean_text(phone) else ''
    email_value = clean_text(email)
    if phone_digits:
        fields['PHONE'] = [{'VALUE': phone_digits, 'VALUE_TYPE': 'MOBILE'}]
    if email_value:
        fields['EMAIL'] = [{'VALUE': email_value, 'VALUE_TYPE': 'WORK'}]
    if not fields:
        return None

    data = client.call('crm.contact.add', {'fields': fields})
    contact_id = data.get('result')
    if not contact_id:
        raise BitrixError('CONTACT_CREATE_FAILED', retryable=True)
    return int(contact_id)

from tickets.phone_fields import clean_text, normalize_phone

ALLOWED_CHANNELS = {
    'телефон': 'Телефон',
    'phone': 'Телефон',
    'whatsapp': 'WhatsApp',
    'telegram': 'Telegram',
    'email': 'Email',
    'почта': 'Email',
    'e-mail': 'Email',
}


def normalize_channel(raw):
    value = clean_text(raw)
    if not value:
        return '', None
    mapped = ALLOWED_CHANNELS.get(value.lower())
    if not mapped:
        return None, 'Укажите допустимый способ связи: телефон, WhatsApp, Telegram или email'
    return mapped, None


def validate_ticket_contact(phone_raw, email_raw, channel_raw):
    channel, channel_error = normalize_channel(channel_raw)
    if channel_error:
        return None, channel_error

    phone_clean = clean_text(phone_raw)
    email = clean_text(email_raw)
    phone = ''
    if phone_clean:
        phone = normalize_phone(phone_clean)
        if not phone:
            return None, 'Укажите телефон цифрами, без букв'

    if not channel:
        if phone:
            channel = 'Телефон'
        elif email:
            channel = 'Email'
        else:
            return None, 'Укажите телефон или email для связи'

    if channel == 'Email':
        if not email or '@' not in email:
            return None, 'Укажите email для связи'
    elif not phone:
        return None, 'Укажите телефон для связи'

    return {
        'phone': phone,
        'email': email,
        'communication_method': channel,
    }, None

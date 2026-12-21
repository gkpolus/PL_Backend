import re

from faqs.models import FAQItem


QUESTION_LIMIT = 255
DOOR_WIDTHS = {'860', '880', '960', '980'}


def parse_faq_pairs(raw):
    if raw is None:
        raise ValueError('Нужен список faq')
    if not isinstance(raw, list):
        raise ValueError('faq должен быть списком пар question / answer')
    ordered = []
    index_by_question = {}
    duplicates = 0
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError('Элемент faq должен быть объектом')
        question = ' '.join(str(item.get('question') or '').split())
        answer = ' '.join(str(item.get('answer') or '').split())
        if not question and not answer:
            continue
        if not question or not answer:
            raise ValueError('У каждой пары FAQ нужны вопрос и ответ')
        if len(question) > QUESTION_LIMIT:
            raise ValueError(f'Вопрос длиннее {QUESTION_LIMIT} символов')
        key = question.casefold()
        pair = {'question': question, 'answer': answer}
        if key in index_by_question:
            duplicates += 1
            ordered[index_by_question[key]] = pair
            continue
        index_by_question[key] = len(ordered)
        ordered.append(pair)
    return ordered, duplicates


def faq_rows(product):
    return [
        {'question': row.question, 'answer': row.answer}
        for row in product.faq.all().order_by('id')
    ]


def replace_faq(product, pairs):
    FAQItem.objects.filter(item=product).delete()
    if pairs:
        FAQItem.objects.bulk_create([
            FAQItem(item=product, question=pair['question'], answer=pair['answer'])
            for pair in pairs
        ])
    return len(pairs)


def faq_warnings(product, pairs, merged_duplicates=0):
    warnings = []
    if merged_duplicates:
        warnings.append(f'Повторяющиеся вопросы объединены: {merged_duplicates}. Новые копии не созданы.')
    name = product.name or ''
    folded_name = name.casefold()
    folded_faq = ' '.join(f"{pair['question']} {pair['answer']}" for pair in pairs).casefold()
    name_widths = {token for token in re.findall(r'\b(\d{3})\b', name) if token in DOOR_WIDTHS}
    if name_widths:
        mentioned = {token for token in re.findall(r'\b(\d{3})\b', folded_faq) if token in DOOR_WIDTHS}
        extra = mentioned - name_widths
        if extra:
            warnings.append(
                'Ширина в FAQ (' + ', '.join(sorted(extra)) + ') не совпадает с названием ('
                + ', '.join(sorted(name_widths)) + '). Сверьте вопросы именно с этой дверью.'
            )
    if 'прав' in folded_name and re.search(r'лев(ая|ое|ый|ого|ую)', folded_faq) and not re.search(r'прав(ая|ое|ый|ого|ую)', folded_faq):
        warnings.append('В FAQ указано левое открывание, в названии — правое.')
    if 'лев' in folded_name and re.search(r'прав(ая|ое|ый|ого|ую)', folded_faq) and not re.search(r'лев(ая|ое|ый|ого|ую)', folded_faq):
        warnings.append('В FAQ указано правое открывание, в названии — левое.')
    if 'внутрен' in folded_name and 'наруж' in folded_faq and 'внут' not in folded_faq:
        warnings.append('В FAQ указано наружное открывание, в названии — внутреннее.')
    if 'наруж' in folded_name and 'внут' in folded_faq and 'наруж' not in folded_faq:
        warnings.append('В FAQ указано внутреннее открывание, в названии — наружное.')
    return warnings

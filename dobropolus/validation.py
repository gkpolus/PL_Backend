from datetime import date
import hashlib
from io import BytesIO
import re
import warnings

from django.utils import timezone
from PIL import Image
from pypdf import PdfReader
from rest_framework import serializers


class Details(serializers.Serializer):
    date = serializers.DateField(input_formats=["%Y-%m-%d"])
    fund = serializers.CharField(max_length=140)
    purpose = serializers.CharField(max_length=240)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    revision = serializers.IntegerField(min_value=1, required=False)

    def validate_date(self, value):
        today = timezone.localdate() if timezone.is_aware(timezone.now()) else date.today()
        if value > today:
            raise serializers.ValidationError("Укажи дату не позднее сегодняшней.")
        return value

    def validate_amount(self, value):
        if value <= 0 or not re.fullmatch(r"\d{1,10}(?:\.\d{1,2})?", str(self.initial_data["amount"])):
            raise serializers.ValidationError("Укажи положительную сумму с точностью до копейки.")
        return value

    def validate(self, data):
        for key in ("fund", "purpose"):
            data[key] = " ".join(data[key].split())
            if re.search(r"[<>\x00-\x1f\u202a-\u202e\u2066-\u2069]", data[key]):
                raise serializers.ValidationError({key: "Недопустимый символ."})
        return data


def check_file(f):
    if not f or f.size > 5*1024*1024:
        raise serializers.ValidationError("Нужен непустой чек до 5 МБ.")
    raw = f.read(5*1024*1024+1)
    ext = f.name.rsplit(".", 1)[-1].lower()
    try:
        if ext == "pdf" and raw.startswith(b"%PDF-") and raw.rstrip().endswith(b"%%EOF"):
            reader = PdfReader(BytesIO(raw), strict=True)
            if reader.is_encrypted or not 1 <= len(reader.pages) <= 30:
                raise ValueError()
            root = reader.root_object
            if any(k in root for k in ("/OpenAction","/AA","/AcroForm","/Names")):
                raise ValueError()
            if any("/AA" in p or "/Annots" in p for p in reader.pages):
                raise ValueError()
        elif ext in ("jpeg","jpg","png"):
            ext = "jpg" if ext == "jpeg" else ext
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(raw), formats=["PNG","JPEG"]) as im:
                    if im.width*im.height > 20000000 or im.format != {"jpg":"JPEG","png":"PNG"}[ext]:
                        raise ValueError()
                    im.verify()
                with Image.open(BytesIO(raw), formats=["PNG","JPEG"]) as im:
                    im.load()
        else:
            raise ValueError()
    except Exception:
        raise serializers.ValidationError("Нужен корректный JPG, PNG или простой PDF без защиты и интерактивных элементов.")
    return {"content": raw, "digest": hashlib.sha256(raw).hexdigest(), "format": ext}

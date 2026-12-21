from __future__ import annotations

import os
from typing import Iterable

from django.apps import apps
from django.conf import settings
from django.core.files import File
from django.db.models import FileField
from django.core.files.storage import FileSystemStorage, storages
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Upload existing local MEDIA_ROOT files to configured default storage (e.g. S3)."
    # This command does not depend on URLConf or runtime checks.
    # Disable Django system checks to avoid failures caused by unrelated view/url import errors.
    requires_system_checks = []
    requires_migrations_checks = False

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Only print what would be uploaded/deleted.",
        )
        parser.add_argument(
            "--delete-local",
            action="store_true",
            help="Delete local files from MEDIA_ROOT after successful upload.",
        )
        parser.add_argument(
            "--only-missing",
            action="store_true",
            help="Skip upload if destination storage already has the key.",
        )

    def handle(self, *args, **options):
        dry_run: bool = options["dry_run"]
        delete_local: bool = options["delete_local"]
        only_missing: bool = options["only_missing"]

        if not getattr(settings, "MEDIA_ROOT", None):
            raise RuntimeError("MEDIA_ROOT is not configured; cannot read local files.")

        src_storage = FileSystemStorage(location=settings.MEDIA_ROOT, base_url=settings.MEDIA_URL)
        dst_storage = storages["default"]

        self.stdout.write(f"Source (local): {settings.MEDIA_ROOT}")
        self.stdout.write(f"Destination (default storage): {dst_storage.__class__.__module__}.{dst_storage.__class__.__name__}")
        self.stdout.write(f"Dry-run: {dry_run}, delete-local: {delete_local}, only-missing: {only_missing}")

        total_fields = 0
        uploaded = 0
        skipped_missing_local = 0
        skipped_exists_remote = 0
        deleted = 0
        errors = 0

        for model in apps.get_models():
            file_fields = [f for f in model._meta.get_fields() if isinstance(f, FileField)]
            if not file_fields:
                continue

            qs = model._default_manager.all().only("pk", *[f.name for f in file_fields])
            for obj in qs.iterator(chunk_size=500):
                for field in file_fields:
                    total_fields += 1
                    f = getattr(obj, field.name, None)
                    if not f:
                        continue

                    name = getattr(f, "name", "") or ""
                    if not name:
                        continue

                    # DB stores relative path (key) like "products/2026/04/14/x.jpg"
                    local_path = src_storage.path(name)
                    if not os.path.exists(local_path):
                        skipped_missing_local += 1
                        continue

                    try:
                        if only_missing and dst_storage.exists(name):
                            skipped_exists_remote += 1
                            continue

                        self.stdout.write(f"[{model._meta.label} pk={obj.pk}] {field.name}: {name}")
                        if not dry_run:
                            with open(local_path, "rb") as fh:
                                dst_storage.save(name, File(fh))
                            uploaded += 1

                            if delete_local:
                                os.remove(local_path)
                                deleted += 1
                    except Exception as e:
                        errors += 1
                        self.stderr.write(f"ERROR [{model._meta.label} pk={obj.pk}] {field.name} {name}: {e}")

        self.stdout.write("")
        self.stdout.write("Done.")
        self.stdout.write(f"Scanned file fields: {total_fields}")
        self.stdout.write(f"Uploaded: {uploaded}")
        self.stdout.write(f"Skipped (missing local): {skipped_missing_local}")
        self.stdout.write(f"Skipped (exists remote): {skipped_exists_remote}")
        self.stdout.write(f"Deleted local: {deleted}")
        self.stdout.write(f"Errors: {errors}")

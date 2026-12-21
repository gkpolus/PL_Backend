"""
Copy all objects from one S3-compatible bucket to another (e.g. Timeweb → Selectel).

Default source: TIMEWEB_* env vars.
Default dest:   SELECTEL_* env vars (falls back to AWS_* if SELECTEL_* incomplete).

Typical flow (zero-downtime):
  1) Keep AWS_* = Timeweb (site still works)
  2) Fill SELECTEL_* + run sync
  3) Switch AWS_* to Selectel values and restart

Examples:
  python manage.py sync_s3_buckets --dry-run
  python manage.py sync_s3_buckets --only-missing
  python manage.py sync_s3_buckets --prefix media/
"""

from __future__ import annotations

import os

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from django.core.management.base import BaseCommand, CommandError


def _env(*names: str, default: str = "") -> str:
    for name in names:
        value = os.getenv(name, "").strip()
        if value:
            return value
    return default


class Command(BaseCommand):
    help = "Sync objects between two S3-compatible buckets (Timeweb → Selectel by default)."
    requires_system_checks = []
    requires_migrations_checks = False

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Only list keys that would be copied.",
        )
        parser.add_argument(
            "--only-missing",
            action="store_true",
            help="Skip keys that already exist in the destination bucket.",
        )
        parser.add_argument(
            "--prefix",
            default=os.getenv("AWS_LOCATION_MEDIA", "media").strip("/") + "/",
            help="Object key prefix to sync (default: media/).",
        )
        parser.add_argument(
            "--delete-extra",
            action="store_true",
            help="Delete destination keys under prefix that are missing in source (dangerous).",
        )

    def handle(self, *args, **options):
        dry_run: bool = options["dry_run"]
        only_missing: bool = options["only_missing"]
        prefix: str = options["prefix"] or ""
        delete_extra: bool = options["delete_extra"]

        if prefix and not prefix.endswith("/"):
            prefix = f"{prefix}/"

        src = {
            "endpoint": _env("TIMEWEB_S3_ENDPOINT_URL", default="https://s3.twcstorage.ru"),
            "region": _env("TIMEWEB_S3_REGION_NAME", default="ru-1"),
            "bucket": _env("TIMEWEB_STORAGE_BUCKET_NAME"),
            "access_key": _env("TIMEWEB_ACCESS_KEY_ID"),
            "secret_key": _env("TIMEWEB_SECRET_ACCESS_KEY"),
            "addressing": _env("TIMEWEB_S3_ADDRESSING_STYLE", default="path"),
        }
        # Prefer SELECTEL_* so sync can run while AWS_* still points at Timeweb.
        dst = {
            "endpoint": _env(
                "SELECTEL_S3_ENDPOINT_URL",
                "AWS_S3_ENDPOINT_URL",
                default="https://s3.ru-7.storage.selcloud.ru",
            ),
            "region": _env("SELECTEL_S3_REGION_NAME", "AWS_S3_REGION_NAME", default="ru-7"),
            "bucket": _env("SELECTEL_STORAGE_BUCKET_NAME", "AWS_STORAGE_BUCKET_NAME"),
            "access_key": _env("SELECTEL_ACCESS_KEY_ID", "AWS_ACCESS_KEY_ID"),
            "secret_key": _env("SELECTEL_SECRET_ACCESS_KEY", "AWS_SECRET_ACCESS_KEY"),
            "addressing": _env(
                "SELECTEL_S3_ADDRESSING_STYLE",
                "AWS_S3_ADDRESSING_STYLE",
                default="path",
            ),
        }

        for label, cfg in (("source/TIMEWEB", src), ("dest/SELECTEL", dst)):
            missing = [k for k, v in cfg.items() if k != "addressing" and not v]
            if missing:
                raise CommandError(
                    f"{label} incomplete, missing: {', '.join(missing)}. "
                    "Fill TIMEWEB_* and SELECTEL_* (Access Key / Secret) in .env."
                )

        if src["bucket"] == dst["bucket"] and src["endpoint"] == dst["endpoint"]:
            raise CommandError("Source and destination look the same — aborting.")

        self.stdout.write(f"Source: {src['endpoint']} / {src['bucket']}  prefix={prefix!r}")
        self.stdout.write(f"Dest:   {dst['endpoint']} / {dst['bucket']}")
        self.stdout.write(f"dry-run={dry_run} only-missing={only_missing} delete-extra={delete_extra}")

        src_client = self._client(src)
        dst_client = self._client(dst)

        copied = 0
        skipped = 0
        errors = 0
        listed = 0

        paginator = src_client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=src["bucket"], Prefix=prefix):
            for obj in page.get("Contents") or []:
                key = obj["Key"]
                listed += 1

                if only_missing and self._exists(dst_client, dst["bucket"], key):
                    skipped += 1
                    continue

                self.stdout.write(f"COPY {key} ({obj.get('Size', 0)} bytes)")
                if dry_run:
                    copied += 1
                    continue

                try:
                    # Providers differ → get+put (server-side copy across endpoints is not available).
                    src_obj = src_client.get_object(Bucket=src["bucket"], Key=key)
                    put_kwargs = {
                        "Bucket": dst["bucket"],
                        "Key": key,
                        "Body": src_obj["Body"].read(),
                    }
                    content_type = src_obj.get("ContentType")
                    if content_type:
                        put_kwargs["ContentType"] = content_type
                    dst_client.put_object(**put_kwargs)
                    copied += 1
                except Exception as e:
                    errors += 1
                    self.stderr.write(f"ERROR {key}: {e}")

        deleted = 0
        if delete_extra:
            src_keys = {
                obj["Key"]
                for page in src_client.get_paginator("list_objects_v2").paginate(
                    Bucket=src["bucket"], Prefix=prefix
                )
                for obj in (page.get("Contents") or [])
            }
            for page in dst_client.get_paginator("list_objects_v2").paginate(
                Bucket=dst["bucket"], Prefix=prefix
            ):
                for obj in page.get("Contents") or []:
                    key = obj["Key"]
                    if key in src_keys:
                        continue
                    self.stdout.write(f"DELETE dest {key}")
                    if not dry_run:
                        dst_client.delete_object(Bucket=dst["bucket"], Key=key)
                    deleted += 1

        self.stdout.write("")
        self.stdout.write("Done.")
        self.stdout.write(f"Listed source: {listed}")
        self.stdout.write(f"Copied: {copied}")
        self.stdout.write(f"Skipped (exists): {skipped}")
        self.stdout.write(f"Deleted dest extras: {deleted}")
        self.stdout.write(f"Errors: {errors}")

    def _client(self, cfg: dict):
        addressing = (cfg.get("addressing") or "path").lower()
        return boto3.client(
            "s3",
            endpoint_url=cfg["endpoint"],
            region_name=cfg["region"],
            aws_access_key_id=cfg["access_key"],
            aws_secret_access_key=cfg["secret_key"],
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": addressing},
            ),
        )

    def _exists(self, client, bucket: str, key: str) -> bool:
        try:
            client.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError as e:
            code = str(e.response.get("Error", {}).get("Code", ""))
            if code in ("404", "NoSuchKey", "NotFound"):
                return False
            raise

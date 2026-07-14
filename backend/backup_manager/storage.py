"""
Storage-Backends für Backups. LocalStorageBackend legt Dateien im
Container-Dateisystem ab, S3StorageBackend lädt sie in einen S3(-kompatiblen)
Bucket. Beide bieten dasselbe Interface, sodass services.py backend-agnostisch
bleibt.
"""
from pathlib import Path

from django.conf import settings

from .conf import get_setting


class BaseStorageBackend:
    def upload(self, local_path: Path, remote_name: str) -> str:
        raise NotImplementedError

    def download(self, remote_name: str, local_path: Path):
        raise NotImplementedError

    def list(self):
        raise NotImplementedError

    def delete(self, remote_name: str):
        raise NotImplementedError


class LocalStorageBackend(BaseStorageBackend):
    def __init__(self):
        base = get_setting("LOCAL_DIR", "backups")
        base_path = Path(base)
        self.base_dir = base_path if base_path.is_absolute() else Path(settings.MEDIA_ROOT) / base
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def upload(self, local_path: Path, remote_name: str) -> str:
        target = self.base_dir / remote_name
        if local_path.resolve() != target.resolve():
            target.write_bytes(local_path.read_bytes())
        return str(target)

    def download(self, remote_name: str, local_path: Path):
        source = self.base_dir / remote_name
        local_path.write_bytes(source.read_bytes())

    def list(self):
        return sorted((p.name for p in self.base_dir.glob("*.zip")), reverse=True)

    def delete(self, remote_name: str):
        target = self.base_dir / remote_name
        if target.exists():
            target.unlink()


class S3StorageBackend(BaseStorageBackend):
    def __init__(self):
        import boto3  # nur importieren, wenn S3 tatsächlich genutzt wird

        self.bucket = get_setting("S3_BUCKET")
        if not self.bucket:
            raise ValueError("BACKUP_MANAGER['S3_BUCKET'] ist nicht gesetzt.")
        self.prefix = get_setting("S3_PREFIX", "backups/")
        self.client = boto3.client(
            "s3",
            aws_access_key_id=get_setting("S3_ACCESS_KEY"),
            aws_secret_access_key=get_setting("S3_SECRET_KEY"),
            endpoint_url=get_setting("S3_ENDPOINT_URL"),
            region_name=get_setting("S3_REGION"),
        )

    def _key(self, remote_name: str) -> str:
        return f"{self.prefix}{remote_name}"

    def upload(self, local_path: Path, remote_name: str) -> str:
        key = self._key(remote_name)
        self.client.upload_file(str(local_path), self.bucket, key)
        return key

    def download(self, remote_name: str, local_path: Path):
        self.client.download_file(self.bucket, self._key(remote_name), str(local_path))

    def list(self):
        paginator = self.client.get_paginator("list_objects_v2")
        names = []
        for page in paginator.paginate(Bucket=self.bucket, Prefix=self.prefix):
            for obj in page.get("Contents", []):
                names.append(obj["Key"][len(self.prefix):])
        return sorted(names, reverse=True)

    def delete(self, remote_name: str):
        self.client.delete_object(Bucket=self.bucket, Key=self._key(remote_name))


def get_storage_backend() -> BaseStorageBackend:
    backend = get_setting("STORAGE_BACKEND", "local")
    if backend == "s3":
        return S3StorageBackend()
    return LocalStorageBackend()

from ninja import Schema


class VersionSchema(Schema):
    version: str
    build_date: str | None = None

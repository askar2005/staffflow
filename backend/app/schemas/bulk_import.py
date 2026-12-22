from typing import Literal

from pydantic import BaseModel, Field

ImportType = Literal["faculty", "students"]
RowValidationStatus = Literal["valid", "invalid", "duplicate"]


class ImportFieldDef(BaseModel):
    key: str
    label: str
    required: bool
    description: str
    example: str


class ImportPreviewRow(BaseModel):
    row_number: int = Field(..., ge=1)
    values: dict[str, str]


class ImportPreviewResponse(BaseModel):
    import_type: ImportType
    file_name: str
    headers: list[str]
    suggested_mapping: dict[str, str]
    unmapped_headers: list[str]
    available_fields: list[ImportFieldDef]
    rows: list[ImportPreviewRow]
    total_rows: int


class ImportValidateRequest(BaseModel):
    import_type: ImportType
    mapping: dict[str, str] = Field(default_factory=dict)
    rows: list[ImportPreviewRow]
    default_password: str | None = Field(default=None, max_length=128)


class ValidatedRowResult(BaseModel):
    row_number: int
    status: RowValidationStatus
    mapped_values: dict[str, str]
    cell_errors: dict[str, str] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class ImportValidateResponse(BaseModel):
    import_type: ImportType
    total_rows: int
    valid_count: int
    invalid_count: int
    duplicate_count: int
    missing_required_fields: list[str] = Field(default_factory=list)
    rows: list[ValidatedRowResult]


class BulkImportJsonRequest(BaseModel):
    mapping: dict[str, str] = Field(default_factory=dict)
    rows: list[ImportPreviewRow]
    default_password: str | None = Field(default=None, max_length=128)
    skip_invalid: bool = True


class BulkImportRowError(BaseModel):
    row_number: int
    identifier: str | None = None
    email: str | None = None
    status: Literal["invalid", "duplicate", "failed"] = "invalid"
    reason: str


class BulkImportResponse(BaseModel):
    import_type: ImportType
    total_rows: int
    imported_count: int
    skipped_count: int
    failed_count: int
    duplicate_count: int
    errors: list[BulkImportRowError] = Field(default_factory=list)
    imported_ids: list[str] = Field(default_factory=list)


class ErrorReportRequest(BaseModel):
    import_type: ImportType
    format: Literal["xlsx", "csv"] = "xlsx"
    errors: list[BulkImportRowError]

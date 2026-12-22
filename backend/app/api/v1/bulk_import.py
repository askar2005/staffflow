from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.database import get_db
from app.core.exceptions import BadRequestError
from app.models.user import User, UserRole
from app.schemas.bulk_import import (
    BulkImportJsonRequest,
    BulkImportResponse,
    ErrorReportRequest,
    ImportPreviewResponse,
    ImportType,
    ImportValidateRequest,
    ImportValidateResponse,
)
from app.services.bulk_import_service import BulkImportService

router = APIRouter(prefix="/admin", tags=["Bulk Import"])
service = BulkImportService()


@router.get(
    "/bulk-import/template/{import_type}",
    status_code=status.HTTP_200_OK,
)
def download_import_template(
    import_type: ImportType,
    _: User = Depends(require_roles(UserRole.HOD)),
) -> Response:
    content = service.build_template_xlsx(import_type)
    filename = f"staffflow_{import_type}_import_template.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/bulk-import/preview",
    response_model=ImportPreviewResponse,
    status_code=status.HTTP_200_OK,
)
async def preview_import_file(
    import_type: ImportType = Form(...),
    file: UploadFile = File(...),
    _: User = Depends(require_roles(UserRole.HOD)),
) -> ImportPreviewResponse:
    raw = await file.read()
    return service.parse_uploaded_file(
        filename=file.filename or "",
        raw_bytes=raw,
        import_type=import_type,
    )


@router.post(
    "/bulk-import/validate",
    response_model=ImportValidateResponse,
    status_code=status.HTTP_200_OK,
)
def validate_import_rows(
    payload: ImportValidateRequest,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> ImportValidateResponse:
    return service.validate_rows(
        db,
        import_type=payload.import_type,
        mapping=payload.mapping,
        rows=payload.rows,
        default_password=payload.default_password,
    )


@router.post(
    "/bulk-import/error-report",
    status_code=status.HTTP_200_OK,
)
def download_error_report(
    payload: ErrorReportRequest,
    _: User = Depends(require_roles(UserRole.HOD)),
) -> Response:
    content, media_type, filename = service.build_error_report(
        import_type=payload.import_type,
        fmt=payload.format,
        errors=payload.errors,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/faculty/bulk-import",
    response_model=BulkImportResponse,
    status_code=status.HTTP_200_OK,
)
def bulk_import_faculty_json(
    payload: BulkImportJsonRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> BulkImportResponse:
    return service.import_faculty(
        db,
        mapping=payload.mapping,
        rows=payload.rows,
        default_password=payload.default_password,
        skip_invalid=payload.skip_invalid,
        actor=current_user,
    )


@router.post(
    "/faculty/bulk-import/upload",
    response_model=BulkImportResponse,
    status_code=status.HTTP_200_OK,
)
async def bulk_import_faculty_file(
    file: UploadFile = File(...),
    default_password: str | None = Form(default=None),
    skip_invalid: bool = Form(default=True),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> BulkImportResponse:
    raw = await file.read()
    preview = service.parse_uploaded_file(
        filename=file.filename or "",
        raw_bytes=raw,
        import_type="faculty",
    )
    if not preview.suggested_mapping:
        raise BadRequestError("Could not detect any matching columns in uploaded file.")
    return service.import_faculty(
        db,
        mapping=preview.suggested_mapping,
        rows=preview.rows,
        default_password=default_password,
        skip_invalid=skip_invalid,
        actor=current_user,
    )


@router.post(
    "/students/bulk-import",
    response_model=BulkImportResponse,
    status_code=status.HTTP_200_OK,
)
def bulk_import_students_json(
    payload: BulkImportJsonRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> BulkImportResponse:
    return service.import_students(
        db,
        mapping=payload.mapping,
        rows=payload.rows,
        default_password=payload.default_password,
        skip_invalid=payload.skip_invalid,
        actor=current_user,
    )


@router.post(
    "/students/bulk-import/upload",
    response_model=BulkImportResponse,
    status_code=status.HTTP_200_OK,
)
async def bulk_import_students_file(
    file: UploadFile = File(...),
    default_password: str | None = Form(default=None),
    skip_invalid: bool = Form(default=True),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> BulkImportResponse:
    raw = await file.read()
    preview = service.parse_uploaded_file(
        filename=file.filename or "",
        raw_bytes=raw,
        import_type="students",
    )
    if not preview.suggested_mapping:
        raise BadRequestError("Could not detect any matching columns in uploaded file.")
    return service.import_students(
        db,
        mapping=preview.suggested_mapping,
        rows=preview.rows,
        default_password=default_password,
        skip_invalid=skip_invalid,
        actor=current_user,
    )

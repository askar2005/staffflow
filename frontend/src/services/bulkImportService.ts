import { apiClient } from './api'

export type ImportType = 'faculty' | 'students'
export type RowValidationStatus = 'valid' | 'invalid' | 'duplicate'

export interface ImportFieldDef {
  key: string
  label: string
  required: boolean
  description: string
  example: string
}

export interface ImportPreviewRow {
  row_number: number
  values: Record<string, string>
}

export interface ImportPreviewResponse {
  import_type: ImportType
  file_name: string
  headers: string[]
  suggested_mapping: Record<string, string>
  unmapped_headers: string[]
  available_fields: ImportFieldDef[]
  rows: ImportPreviewRow[]
  total_rows: number
}

export interface ValidatedRowResult {
  row_number: number
  status: RowValidationStatus
  mapped_values: Record<string, string>
  cell_errors: Record<string, string>
  errors: string[]
}

export interface ImportValidateResponse {
  import_type: ImportType
  total_rows: number
  valid_count: number
  invalid_count: number
  duplicate_count: number
  missing_required_fields: string[]
  rows: ValidatedRowResult[]
}

export interface BulkImportRowError {
  row_number: number
  identifier?: string | null
  email?: string | null
  status: 'invalid' | 'duplicate' | 'failed'
  reason: string
}

export interface BulkImportResponse {
  import_type: ImportType
  total_rows: number
  imported_count: number
  skipped_count: number
  failed_count: number
  duplicate_count: number
  errors: BulkImportRowError[]
  imported_ids: string[]
}

function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

export const bulkImportService = {
  async downloadTemplate(importType: ImportType): Promise<void> {
    const res = await apiClient.get<Blob>(`/admin/bulk-import/template/${importType}`, {
      responseType: 'blob',
    })
    triggerBlobDownload(res.data, `staffflow_${importType}_import_template.xlsx`)
  },

  async previewFile(importType: ImportType, file: File): Promise<ImportPreviewResponse> {
    const formData = new FormData()
    formData.append('import_type', importType)
    formData.append('file', file)
    const res = await apiClient.post<ImportPreviewResponse>(
      '/admin/bulk-import/preview',
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
      }
    )
    return res.data
  },

  async validateRows(payload: {
    import_type: ImportType
    mapping: Record<string, string>
    rows: ImportPreviewRow[]
    default_password?: string
  }): Promise<ImportValidateResponse> {
    const res = await apiClient.post<ImportValidateResponse>(
      '/admin/bulk-import/validate',
      payload
    )
    return res.data
  },

  async executeImport(
    importType: ImportType,
    payload: {
      mapping: Record<string, string>
      rows: ImportPreviewRow[]
      default_password?: string
      skip_invalid: boolean
    }
  ): Promise<BulkImportResponse> {
    const endpoint =
      importType === 'faculty'
        ? '/admin/faculty/bulk-import'
        : '/admin/students/bulk-import'
    const res = await apiClient.post<BulkImportResponse>(endpoint, payload)
    return res.data
  },

  async downloadErrorReport(payload: {
    import_type: ImportType
    format: 'xlsx' | 'csv'
    errors: BulkImportRowError[]
  }): Promise<void> {
    const res = await apiClient.post<Blob>('/admin/bulk-import/error-report', payload, {
      responseType: 'blob',
    })
    triggerBlobDownload(
      res.data,
      `staffflow_${payload.import_type}_import_errors.${payload.format}`
    )
  },
}

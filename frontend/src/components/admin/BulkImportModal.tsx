import { useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  RefreshCw,
  Trash2,
  Upload,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { useToast } from '@/components/ui/use-toast'
import { extractApiErrorMessage } from '@/services/api'
import {
  bulkImportService,
  type BulkImportResponse,
  type ImportPreviewResponse,
  type ImportPreviewRow,
  type ImportType,
  type ImportValidateResponse,
} from '@/services/bulkImportService'

interface BulkImportModalProps {
  open: boolean
  onClose: () => void
  defaultImportType: ImportType
}

type WizardStep = 'upload' | 'preview' | 'confirm' | 'result'

const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024

export function BulkImportModal({
  open,
  onClose,
  defaultImportType,
}: BulkImportModalProps) {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  const [step, setStep] = useState<WizardStep>('upload')
  const [importType, setImportType] = useState<ImportType>(defaultImportType)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [defaultPassword, setDefaultPassword] = useState('')
  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null)
  const [mapping, setMapping] = useState<Record<string, string>>({})
  const [rows, setRows] = useState<ImportPreviewRow[]>([])
  const [validation, setValidation] = useState<ImportValidateResponse | null>(null)
  const [result, setResult] = useState<BulkImportResponse | null>(null)
  const [localError, setLocalError] = useState<string | null>(null)

  const resetAll = (nextType: ImportType = defaultImportType) => {
    setStep('upload')
    setImportType(nextType)
    setSelectedFile(null)
    setDefaultPassword('')
    setPreview(null)
    setMapping({})
    setRows([])
    setValidation(null)
    setResult(null)
    setLocalError(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const handleClose = () => {
    resetAll(defaultImportType)
    onClose()
  }

  const validateMutation = useMutation({
    mutationFn: (args: {
      type: ImportType
      nextMapping: Record<string, string>
      nextRows: ImportPreviewRow[]
      pwd?: string
    }) =>
      bulkImportService.validateRows({
        import_type: args.type,
        mapping: args.nextMapping,
        rows: args.nextRows,
        default_password: args.pwd?.trim() || undefined,
      }),
    onSuccess: (data) => {
      setValidation(data)
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Validation failed',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const previewMutation = useMutation({
    mutationFn: async (file: File) => {
      const parsed = await bulkImportService.previewFile(importType, file)
      const validated = await bulkImportService.validateRows({
        import_type: importType,
        mapping: parsed.suggested_mapping,
        rows: parsed.rows,
        default_password: defaultPassword.trim() || undefined,
      })
      return { parsed, validated }
    },
    onSuccess: ({ parsed, validated }) => {
      setPreview(parsed)
      setMapping(parsed.suggested_mapping)
      setRows(parsed.rows)
      setValidation(validated)
      setLocalError(null)
      setStep('preview')
    },
    onError: (err) => {
      setLocalError(extractApiErrorMessage(err))
    },
  })

  const importMutation = useMutation({
    mutationFn: (skipInvalid: boolean) =>
      bulkImportService.executeImport(importType, {
        mapping,
        rows,
        default_password: defaultPassword.trim() || undefined,
        skip_invalid: skipInvalid,
      }),
    onSuccess: (data) => {
      setResult(data)
      setStep('result')
      if (data.imported_count > 0) {
        void queryClient.invalidateQueries({ queryKey: ['faculty'] })
        void queryClient.invalidateQueries({ queryKey: ['students'] })
        void queryClient.invalidateQueries({ queryKey: ['hod-dashboard'] })
        showToast({
          variant: data.failed_count > 0 ? 'warning' : 'success',
          title: `Imported ${data.imported_count} ${importType === 'faculty' ? 'faculty' : 'student'} record(s)`,
          description:
            data.failed_count > 0
              ? `${data.failed_count} row(s) skipped due to validation or duplicate errors.`
              : 'All valid records have been added to PostgreSQL.',
        })
      } else {
        showToast({
          variant: 'warning',
          title: 'No records imported',
          description: 'Review the error details or download the error report.',
        })
      }
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Bulk import failed',
        description: extractApiErrorMessage(err),
      })
    },
  })

  const handleFileSelect = (file: File | null) => {
    if (!file) return
    const lower = file.name.toLowerCase()
    if (!lower.endsWith('.xlsx') && !lower.endsWith('.csv')) {
      setLocalError('Invalid file type. Please upload an .xlsx or .csv file.')
      return
    }
    if (file.size === 0) {
      setLocalError('The selected file is empty.')
      return
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setLocalError('File size exceeds the 5 MB maximum limit.')
      return
    }
    setLocalError(null)
    setSelectedFile(file)
    previewMutation.mutate(file)
  }

  const handleMappingChange = (header: string, targetField: string) => {
    const nextMapping = { ...mapping }
    if (!targetField) {
      delete nextMapping[header]
    } else {
      for (const [k, v] of Object.entries(nextMapping)) {
        if (v === targetField) {
          delete nextMapping[k]
        }
      }
      nextMapping[header] = targetField
    }
    setMapping(nextMapping)
    validateMutation.mutate({
      type: importType,
      nextMapping,
      nextRows: rows,
      pwd: defaultPassword,
    })
  }

  const handleCellEdit = (rowNumber: number, header: string, nextValue: string) => {
    setRows((prev) =>
      prev.map((r) =>
        r.row_number === rowNumber
          ? { ...r, values: { ...r.values, [header]: nextValue } }
          : r
      )
    )
  }

  const handleRevalidate = () => {
    validateMutation.mutate({
      type: importType,
      nextMapping: mapping,
      nextRows: rows,
      pwd: defaultPassword,
    })
  }

  const handleDownloadTemplate = async () => {
    try {
      await bulkImportService.downloadTemplate(importType)
      showToast({
        variant: 'success',
        title: 'Template downloaded',
        description: `staffflow_${importType}_import_template.xlsx`,
      })
    } catch (err) {
      showToast({
        variant: 'error',
        title: 'Failed to download template',
        description: extractApiErrorMessage(err),
      })
    }
  }

  const handleDownloadErrors = async (format: 'xlsx' | 'csv') => {
    if (!result || result.errors.length === 0) return
    try {
      await bulkImportService.downloadErrorReport({
        import_type: importType,
        format,
        errors: result.errors,
      })
    } catch (err) {
      showToast({
        variant: 'error',
        title: 'Failed to download error report',
        description: extractApiErrorMessage(err),
      })
    }
  }

  const unmappedColumns = preview
    ? preview.headers.filter((h) => !mapping[h])
    : []

  return (
    <Dialog
      open={open}
      onClose={handleClose}
      title="Import from Excel"
      description="Upload an .xlsx or .csv spreadsheet to validate, map fields, and bulk-import records."
      maxWidthClass="max-w-5xl"
    >
      <div className="space-y-5">
        {/* Step Indicator */}
        <div className="flex flex-wrap items-center gap-2 border-b border-[#E2E8F0] pb-3 text-xs font-medium">
          {[
            { id: 'upload', label: '1. Select & Upload' },
            { id: 'preview', label: '2. Map & Preview' },
            { id: 'confirm', label: '3. Confirm Import' },
            { id: 'result', label: '4. Results' },
          ].map((item) => {
            const active = step === item.id
            return (
              <span
                key={item.id}
                className={`rounded-full px-3 py-1 ${
                  active
                    ? 'bg-[#142B4A] text-white'
                    : 'bg-[#F1F5F9] text-[#64748B]'
                }`}
              >
                {item.label}
              </span>
            )
          })}
        </div>

        {/* STEP 1-3: UPLOAD & TEMPLATE */}
        {step === 'upload' && (
          <div className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="bulk-import-type">Import Type</Label>
                <Select
                  id="bulk-import-type"
                  value={importType}
                  onChange={(e) => {
                    const next = e.target.value as ImportType
                    resetAll(next)
                  }}
                >
                  <option value="faculty">Faculty Import</option>
                  <option value="students">Student Import</option>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="bulk-default-password">
                  Default Initial Password (Optional)
                </Label>
                <Input
                  id="bulk-default-password"
                  type="password"
                  placeholder="Min 8 chars if file omits password column"
                  value={defaultPassword}
                  onChange={(e) => setDefaultPassword(e.target.value)}
                />
              </div>
            </div>

            {/* Template Card */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#DCE5F0] bg-[#F8FAFC] p-4">
              <div className="flex items-start gap-3">
                <FileSpreadsheet className="mt-0.5 h-5 w-5 text-[#2563EB]" />
                <div>
                  <p className="text-sm font-semibold text-[#142B4A]">
                    Download {importType === 'faculty' ? 'Faculty' : 'Student'} Excel Template
                  </p>
                  <p className="text-xs text-[#64748B]">
                    Includes exact backend column headers, sample row, and field instructions.
                  </p>
                </div>
              </div>
              <Button variant="outline" size="sm" onClick={handleDownloadTemplate}>
                <Download className="h-4 w-4" />
                Download .xlsx Template
              </Button>
            </div>

            {/* Drag & Drop Upload Zone */}
            <div
              onDragOver={(e) => {
                e.preventDefault()
                setIsDragging(true)
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(e) => {
                e.preventDefault()
                setIsDragging(false)
                handleFileSelect(e.dataTransfer.files?.[0] ?? null)
              }}
              className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
                isDragging
                  ? 'border-[#2563EB] bg-[#EFF6FF]'
                  : 'border-[#CBD5E1] bg-[#F8FAFC] hover:border-[#94A3B8]'
              }`}
            >
              <Upload className="mb-3 h-8 w-8 text-[#2563EB]" />
              <p className="text-sm font-semibold text-[#142B4A]">
                Drag and drop your Excel (.xlsx) or CSV (.csv) file here
              </p>
              <p className="mt-1 text-xs text-[#64748B]">
                Maximum file size: 5 MB • Up to 5,000 rows
              </p>
              <div className="mt-4 flex items-center gap-2">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".xlsx,.csv"
                  className="hidden"
                  onChange={(e) => handleFileSelect(e.target.files?.[0] ?? null)}
                />
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  disabled={previewMutation.isPending}
                  onClick={() => fileInputRef.current?.click()}
                >
                  {previewMutation.isPending ? 'Parsing file...' : 'Browse File'}
                </Button>
                {selectedFile && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => resetAll(importType)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Clear
                  </Button>
                )}
              </div>
              {selectedFile && (
                <p className="mt-2 text-xs font-medium text-[#142B4A]">
                  Selected: {selectedFile.name} ({(selectedFile.size / 1024).toFixed(1)} KB)
                </p>
              )}
            </div>

            {localError && (
              <div className="flex items-start gap-2 rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3 text-sm text-[#991B1B]">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{localError}</span>
              </div>
            )}

            <div className="flex justify-end border-t border-[#E2E8F0] pt-4">
              <Button variant="outline" onClick={handleClose}>
                Cancel
              </Button>
            </div>
          </div>
        )}

        {/* STEP 4-5: FIELD MAPPING & PREVIEW */}
        {step === 'preview' && preview && validation && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="neutral">Total: {validation.total_rows}</Badge>
                <Badge variant="success">Valid: {validation.valid_count}</Badge>
                <Badge variant="error">Invalid: {validation.invalid_count}</Badge>
                <Badge variant="warning">Duplicate: {validation.duplicate_count}</Badge>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleRevalidate}
                  disabled={validateMutation.isPending}
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  {validateMutation.isPending ? 'Validating...' : 'Re-validate'}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => resetAll(importType)}
                >
                  Re-upload File
                </Button>
              </div>
            </div>

            {validation.missing_required_fields.length > 0 && (
              <div className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
                <strong>Missing required field mapping:</strong>{' '}
                {validation.missing_required_fields.join(', ')}
              </div>
            )}

            {unmappedColumns.length > 0 && (
              <div className="rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#92400E]">
                <strong>Unmapped columns ({unmappedColumns.length}):</strong>{' '}
                {unmappedColumns.join(', ')}. Map them below or leave ignored.
              </div>
            )}

            {/* Field Mapping Grid */}
            <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-[#475569]">
                Column Mapping (Excel Column → StaffFlow Field)
              </p>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {preview.headers.map((header) => (
                  <div
                    key={header}
                    className="flex items-center justify-between gap-2 rounded border border-[#E2E8F0] bg-white px-2.5 py-1.5"
                  >
                    <span className="truncate text-xs font-medium text-[#142B4A]" title={header}>
                      {header}
                    </span>
                    <Select
                      className="h-7 w-40 text-xs"
                      value={mapping[header] ?? ''}
                      onChange={(e) => handleMappingChange(header, e.target.value)}
                    >
                      <option value="">-- Ignore Column --</option>
                      {preview.available_fields.map((f) => (
                        <option key={f.key} value={f.key}>
                          {f.label}
                          {f.required ? ' *' : ''}
                        </option>
                      ))}
                    </Select>
                  </div>
                ))}
              </div>
            </div>

            {/* Editable Preview Table */}
            <div className="max-h-72 overflow-auto rounded-lg border border-[#E2E8F0]">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="sticky top-0 z-10 bg-[#142B4A] text-white">
                  <tr>
                    <th className="px-2.5 py-2 font-semibold">Row</th>
                    <th className="px-2.5 py-2 font-semibold">Status</th>
                    {preview.headers.map((h) => (
                      <th key={h} className="px-2.5 py-2 font-semibold">
                        {h}
                        {mapping[h] ? ` (${mapping[h]})` : ''}
                      </th>
                    ))}
                    <th className="px-2.5 py-2 font-semibold">Validation Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2E8F0] bg-white">
                  {rows.slice(0, 200).map((row) => {
                    const vRow = validation.rows.find(
                      (vr) => vr.row_number === row.row_number
                    )
                    const rowStatus = vRow?.status ?? 'valid'
                    return (
                      <tr
                        key={row.row_number}
                        className={
                          rowStatus === 'valid'
                            ? ''
                            : rowStatus === 'duplicate'
                              ? 'bg-[#FFFBEB]/60'
                              : 'bg-[#FEF2F2]/60'
                        }
                      >
                        <td className="px-2.5 py-1.5 font-medium text-[#475569]">
                          {row.row_number}
                        </td>
                        <td className="px-2.5 py-1.5">
                          <Badge
                            variant={
                              rowStatus === 'valid'
                                ? 'success'
                                : rowStatus === 'duplicate'
                                  ? 'warning'
                                  : 'error'
                            }
                          >
                            {rowStatus}
                          </Badge>
                        </td>
                        {preview.headers.map((header) => {
                          const targetField = mapping[header]
                          const cellErr = targetField
                            ? vRow?.cell_errors[targetField]
                            : undefined
                          return (
                            <td key={header} className="px-1.5 py-1">
                              <input
                                type="text"
                                value={row.values[header] ?? ''}
                                onChange={(e) =>
                                  handleCellEdit(row.row_number, header, e.target.value)
                                }
                                title={cellErr || undefined}
                                className={`w-32 rounded border px-1.5 py-1 text-xs focus:outline-none ${
                                  cellErr
                                    ? 'border-[#DC2626] bg-[#FEF2F2] text-[#991B1B]'
                                    : 'border-[#E2E8F0] bg-white text-[#172033]'
                                }`}
                              />
                            </td>
                          )
                        })}
                        <td className="max-w-xs px-2.5 py-1.5 text-[11px] text-[#991B1B]">
                          {vRow?.errors.length ? vRow.errors.join(' | ') : 'OK'}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            {rows.length > 200 && (
              <p className="text-xs text-[#64748B]">
                Showing first 200 rows in preview table; all {rows.length} rows are validated and will be processed.
              </p>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E8F0] pt-4">
              <Button variant="outline" onClick={() => setStep('upload')}>
                Back
              </Button>
              <Button
                variant="primary"
                disabled={validation.valid_count === 0 || validateMutation.isPending}
                onClick={() => setStep('confirm')}
              >
                Continue to Confirmation ({validation.valid_count} valid)
              </Button>
            </div>
          </div>
        )}

        {/* STEP 7: CONFIRMATION */}
        {step === 'confirm' && validation && (
          <div className="space-y-4">
            <div className="rounded-xl border border-[#DCE5F0] bg-[#F8FAFC] p-5">
              <h3 className="text-base font-semibold text-[#142B4A]">
                Ready to Import {importType === 'faculty' ? 'Faculty' : 'Student'} Records
              </h3>
              <p className="mt-1 text-sm text-[#475569]">
                Review the final validation counts before writing to PostgreSQL. Invalid and duplicate rows will never be inserted.
              </p>
              <div className="mt-4 grid gap-3 sm:grid-cols-4">
                <div className="rounded-lg border border-[#E2E8F0] bg-white p-3">
                  <p className="text-xs text-[#64748B]">Total Rows</p>
                  <p className="text-xl font-bold text-[#142B4A]">{validation.total_rows}</p>
                </div>
                <div className="rounded-lg border border-[#BBF7D0] bg-[#F0FDF4] p-3">
                  <p className="text-xs text-[#166534]">Valid to Import</p>
                  <p className="text-xl font-bold text-[#15803D]">{validation.valid_count}</p>
                </div>
                <div className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3">
                  <p className="text-xs text-[#991B1B]">Invalid Rows</p>
                  <p className="text-xl font-bold text-[#B91C1C]">{validation.invalid_count}</p>
                </div>
                <div className="rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-3">
                  <p className="text-xs text-[#92400E]">Duplicate Rows</p>
                  <p className="text-xl font-bold text-[#B45309]">{validation.duplicate_count}</p>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E8F0] pt-4">
              <Button variant="outline" onClick={() => setStep('preview')}>
                Cancel &amp; Fix Errors
              </Button>
              <div className="flex items-center gap-2">
                <Button
                  variant="primary"
                  disabled={validation.valid_count === 0 || importMutation.isPending}
                  onClick={() => importMutation.mutate(true)}
                >
                  {importMutation.isPending
                    ? 'Importing...'
                    : `Import ${validation.valid_count} Valid Record(s)`}
                </Button>
              </div>
            </div>
          </div>
        )}

        {/* STEP 8: RESULTS */}
        {step === 'result' && result && (
          <div className="space-y-4">
            <div className="flex items-start gap-3 rounded-xl border border-[#DCE5F0] bg-[#F8FAFC] p-4">
              <CheckCircle2 className="mt-0.5 h-5 w-5 text-[#16A34A]" />
              <div>
                <h3 className="text-base font-semibold text-[#142B4A]">
                  Bulk Import Completed
                </h3>
                <p className="text-sm text-[#475569]">
                  Processed {result.total_rows} row(s): {result.imported_count} imported,{' '}
                  {result.skipped_count} skipped, {result.duplicate_count} duplicate(s).
                </p>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-5">
              <div className="rounded-lg border border-[#E2E8F0] bg-white p-3">
                <p className="text-xs text-[#64748B]">Processed</p>
                <p className="text-lg font-bold text-[#142B4A]">{result.total_rows}</p>
              </div>
              <div className="rounded-lg border border-[#BBF7D0] bg-[#F0FDF4] p-3">
                <p className="text-xs text-[#166534]">Imported</p>
                <p className="text-lg font-bold text-[#15803D]">{result.imported_count}</p>
              </div>
              <div className="rounded-lg border border-[#E2E8F0] bg-white p-3">
                <p className="text-xs text-[#64748B]">Skipped</p>
                <p className="text-lg font-bold text-[#475569]">{result.skipped_count}</p>
              </div>
              <div className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3">
                <p className="text-xs text-[#991B1B]">Failed</p>
                <p className="text-lg font-bold text-[#B91C1C]">{result.failed_count}</p>
              </div>
              <div className="rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-3">
                <p className="text-xs text-[#92400E]">Duplicates</p>
                <p className="text-lg font-bold text-[#B45309]">{result.duplicate_count}</p>
              </div>
            </div>

            {result.errors.length > 0 && (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-[#991B1B]">
                    Skipped / Failed Rows ({result.errors.length})
                  </p>
                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleDownloadErrors('xlsx')}
                    >
                      <Download className="h-3.5 w-3.5" />
                      Error Report (.xlsx)
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleDownloadErrors('csv')}
                    >
                      <Download className="h-3.5 w-3.5" />
                      Error Report (.csv)
                    </Button>
                  </div>
                </div>
                <div className="max-h-48 overflow-auto rounded-lg border border-[#FECACA]">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[#FEF2F2] text-[#991B1B]">
                      <tr>
                        <th className="px-3 py-2">Row</th>
                        <th className="px-3 py-2">Identifier</th>
                        <th className="px-3 py-2">Email</th>
                        <th className="px-3 py-2">Status</th>
                        <th className="px-3 py-2">Reason</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#FECACA]/60 bg-white">
                      {result.errors.map((err, idx) => (
                        <tr key={`${err.row_number}-${idx}`}>
                          <td className="px-3 py-1.5 font-medium">{err.row_number}</td>
                          <td className="px-3 py-1.5">{err.identifier || '-'}</td>
                          <td className="px-3 py-1.5">{err.email || '-'}</td>
                          <td className="px-3 py-1.5">
                            <Badge variant={err.status === 'duplicate' ? 'warning' : 'error'}>
                              {err.status}
                            </Badge>
                          </td>
                          <td className="px-3 py-1.5 text-[#991B1B]">{err.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div className="flex justify-end border-t border-[#E2E8F0] pt-4">
              <Button variant="primary" onClick={handleClose}>
                Done
              </Button>
            </div>
          </div>
        )}
      </div>
    </Dialog>
  )
}

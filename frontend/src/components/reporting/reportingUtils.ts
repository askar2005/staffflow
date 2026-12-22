import type { ReportAttachmentPayload, ResolutionCategory } from '@/types/api'

export const RESOLUTION_CATEGORY_LABELS: Record<ResolutionCategory, string> = {
  CLASS_RESCHEDULED: 'Class Rescheduled',
  SUBSTITUTE_ARRANGED: 'Substitute Arranged',
  CLASS_CONDUCTED_LATER: 'Class Conducted Later',
  CLASS_CANCELLED_OFFICIALLY: 'Class Cancelled Officially',
  FACULTY_EXPLANATION_ACCEPTED: 'Faculty Explanation Accepted',
  TIMETABLE_CORRECTED: 'Timetable Corrected',
  ADMINISTRATIVE_FOLLOWUP_REQUIRED: 'Administrative Follow-up Required',
  NO_ISSUE_FOUND: 'No Issue Found',
  OTHER: 'Other',
}

export function readFileAsAttachmentPayload(file: File): Promise<ReportAttachmentPayload> {
  return new Promise((resolve, reject) => {
    if (file.size > 2 * 1024 * 1024) {
      reject(new Error('File exceeds the 2 MB maximum size limit.'))
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      const result = typeof reader.result === 'string' ? reader.result : ''
      const base64 = result.includes(',') ? result.split(',')[1] : result
      resolve({
        file_name: file.name,
        mime_type: file.type || 'application/octet-stream',
        content_base64: base64,
      })
    }
    reader.onerror = () => reject(new Error('Unable to read the selected file.'))
    reader.readAsDataURL(file)
  })
}

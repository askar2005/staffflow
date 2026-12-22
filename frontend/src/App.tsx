import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute } from '@/components/routing/ProtectedRoute'
import { ToastProvider } from '@/components/ui/toast'
import { AuthProvider } from '@/context/AuthContext'
import { NotificationSocketProvider } from '@/context/NotificationSocketContext'
import { AdminLayout } from '@/layouts/AdminLayout'
import { FacultyLayout } from '@/layouts/FacultyLayout'
import { StudentLayout } from '@/layouts/StudentLayout'
import { AcademicYearsPage } from '@/pages/admin/AcademicYearsPage'
import { ClassroomsPage } from '@/pages/admin/ClassroomsPage'
import { DepartmentsPage } from '@/pages/admin/DepartmentsPage'
import { FacultyPage } from '@/pages/admin/FacultyPage'
import { FacultyProfilePage } from '@/pages/admin/FacultyProfilePage'
import { HodDashboardPage } from '@/pages/admin/HodDashboardPage'
import { LaboratoriesPage } from '@/pages/admin/LaboratoriesPage'
import { SectionsPage } from '@/pages/admin/SectionsPage'
import { SemestersPage } from '@/pages/admin/SemestersPage'
import { StaffEligibilityPage } from '@/pages/admin/StaffEligibilityPage'
import { StaffQualificationsPage } from '@/pages/admin/StaffQualificationsPage'
import { StaffWorkloadPage } from '@/pages/admin/StaffWorkloadPage'
import { StudentProfilePage } from '@/pages/admin/StudentProfilePage'
import { StudentsPage } from '@/pages/admin/StudentsPage'
import { SubjectDetailPage } from '@/pages/admin/SubjectDetailPage'
import { SubjectsPage } from '@/pages/admin/SubjectsPage'
import { WorkingDaysConfigPage } from '@/pages/admin/WorkingDaysConfigPage'
import { ConflictReportPage } from '@/pages/admin/timetables/ConflictReportPage'
import { GenerateTimetablePage } from '@/pages/admin/timetables/GenerateTimetablePage'
import { RoomLabTimetablesPage } from '@/pages/admin/timetables/RoomLabTimetablesPage'
import { SectionTimetablesPage } from '@/pages/admin/timetables/SectionTimetablesPage'
import { StaffTimetablesPage } from '@/pages/admin/timetables/StaffTimetablesPage'
import { TimetableVersionsPage } from '@/pages/admin/timetables/TimetableVersionsPage'
import { HodLeaveDetailPage } from '@/pages/admin/leaves/HodLeaveDetailPage'
import { HodLeavesListPage } from '@/pages/admin/leaves/HodLeavesListPage'
import { LeaveDashboardPage } from '@/pages/admin/leaves/LeaveDashboardPage'
import { SubstitutionsManagementPage } from '@/pages/admin/leaves/SubstitutionsManagementPage'
import { HodNotificationDashboardPage } from '@/pages/admin/notifications/HodNotificationDashboardPage'
import { HodComplaintAnalyticsPage } from '@/pages/admin/communication/HodComplaintAnalyticsPage'
import { HodComplaintDashboardPage } from '@/pages/admin/communication/HodComplaintDashboardPage'
import { HodComplaintHistoryPage } from '@/pages/admin/communication/HodComplaintHistoryPage'
import { HodReportDetailPage } from '@/pages/admin/communication/HodReportDetailPage'
import { HodSessionIncidentsPage } from '@/pages/admin/communication/HodSessionIncidentsPage'
import { LoginPage } from '@/pages/auth/LoginPage'
import { NotificationSettingsPage } from '@/pages/common/NotificationSettingsPage'
import { NotificationsPage } from '@/pages/common/NotificationsPage'
import { ApplyLeavePage } from '@/pages/faculty/ApplyLeavePage'
import { FacultyDashboardPage } from '@/pages/faculty/FacultyDashboardPage'
import { FacultyReportsPage } from '@/pages/faculty/FacultyReportsPage'
import { FacultyTimetablePage } from '@/pages/faculty/FacultyTimetablePage'
import { MyLeavesPage } from '@/pages/faculty/MyLeavesPage'
import { MySubstitutionsPage } from '@/pages/faculty/MySubstitutionsPage'
import { MyReportsPage } from '@/pages/student/MyReportsPage'
import { ReportClassIssuePage } from '@/pages/student/ReportClassIssuePage'
import { StudentDashboardPage } from '@/pages/student/StudentDashboardPage'
import { StudentTimetablePage } from '@/pages/student/StudentTimetablePage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <NotificationSocketProvider>
            <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage defaultRole="HOD" />} />
              <Route path="/login/admin" element={<LoginPage defaultRole="HOD" />} />
              <Route path="/login/faculty" element={<LoginPage defaultRole="FACULTY" />} />
              <Route path="/login/student" element={<LoginPage defaultRole="STUDENT" />} />

              {/* HOD / Admin Routes */}
              <Route element={<ProtectedRoute allowedRoles={['HOD']} />}>
                <Route path="/admin" element={<AdminLayout />}>
                  <Route index element={<HodDashboardPage />} />
                  <Route path="departments" element={<DepartmentsPage />} />
                  <Route path="faculty" element={<FacultyPage />} />
                  <Route path="faculty/:id" element={<FacultyProfilePage />} />
                  <Route path="students" element={<StudentsPage />} />
                  <Route path="students/:id" element={<StudentProfilePage />} />
                  <Route path="academic-years" element={<AcademicYearsPage />} />
                  <Route path="semesters" element={<SemestersPage />} />
                  <Route path="sections" element={<SectionsPage />} />
                  <Route path="working-days" element={<WorkingDaysConfigPage />} />
                  <Route path="subjects" element={<SubjectsPage />} />
                  <Route path="subjects/:id" element={<SubjectDetailPage />} />
                  <Route path="staff-qualifications" element={<StaffQualificationsPage />} />
                  <Route path="staff-eligibility" element={<StaffEligibilityPage />} />
                  <Route path="staff-workload" element={<StaffWorkloadPage />} />
                  <Route path="classrooms" element={<ClassroomsPage />} />
                  <Route path="laboratories" element={<LaboratoriesPage />} />
                  <Route path="timetables/generate" element={<GenerateTimetablePage />} />
                  <Route path="timetables/sections" element={<SectionTimetablesPage />} />
                  <Route path="timetables/staff" element={<StaffTimetablesPage />} />
                  <Route path="timetables/labs" element={<RoomLabTimetablesPage mode="LAB" />} />
                  <Route path="timetables/rooms" element={<RoomLabTimetablesPage mode="ROOM" />} />
                  <Route path="timetables/conflicts" element={<ConflictReportPage />} />
                  <Route path="timetables/versions" element={<TimetableVersionsPage />} />
                  <Route path="leaves" element={<LeaveDashboardPage />} />
                  <Route path="leaves/applications" element={<HodLeavesListPage />} />
                  <Route path="leaves/pending" element={<HodLeavesListPage pendingOnly />} />
                  <Route
                    path="leaves/recommendations"
                    element={
                      <SubstitutionsManagementPage
                        defaultStatus="AWAITING_HOD_CONFIRMATION"
                        pageTitle="Substitute Recommendations"
                      />
                    }
                  />
                  <Route
                    path="leaves/substitutions"
                    element={<SubstitutionsManagementPage />}
                  />
                  <Route
                    path="leaves/unresolved"
                    element={
                      <SubstitutionsManagementPage
                        defaultStatus="UNRESOLVED"
                        pageTitle="Unresolved Classes"
                      />
                    }
                  />
                  <Route path="leaves/:leaveId" element={<HodLeaveDetailPage />} />
                  <Route path="notifications" element={<NotificationsPage />} />
                  <Route
                    path="notifications/dashboard"
                    element={<HodNotificationDashboardPage />}
                  />
                  <Route path="notifications/settings" element={<NotificationSettingsPage />} />
                  <Route path="communication" element={<HodComplaintDashboardPage />} />
                  <Route
                    path="communication/reports"
                    element={<HodComplaintDashboardPage pageTitle="All Student Reports" showSummaryCards={false} />}
                  />
                  <Route
                    path="communication/pending"
                    element={
                      <HodComplaintDashboardPage
                        defaultStatus="PENDING_VERIFICATION"
                        pageTitle="Pending Verification"
                        showSummaryCards={false}
                      />
                    }
                  />
                  <Route
                    path="communication/investigating"
                    element={
                      <HodComplaintDashboardPage
                        defaultStatus="UNDER_INVESTIGATION"
                        pageTitle="Under Investigation"
                        showSummaryCards={false}
                      />
                    }
                  />
                  <Route
                    path="communication/resolved"
                    element={
                      <HodComplaintDashboardPage
                        defaultStatus="RESOLVED"
                        pageTitle="Resolved Reports"
                        showSummaryCards={false}
                      />
                    }
                  />
                  <Route path="communication/reports/:reportId" element={<HodReportDetailPage />} />
                  <Route path="communication/incidents" element={<HodSessionIncidentsPage />} />
                  <Route
                    path="communication/incidents/:incidentId"
                    element={<HodSessionIncidentsPage />}
                  />
                  <Route path="communication/history" element={<HodComplaintHistoryPage />} />
                  <Route path="communication/analytics" element={<HodComplaintAnalyticsPage />} />
                </Route>
              </Route>

              {/* Faculty Routes */}
              <Route element={<ProtectedRoute allowedRoles={['FACULTY']} />}>
                <Route path="/faculty" element={<FacultyLayout />}>
                  <Route index element={<FacultyDashboardPage />} />
                  <Route path="timetable" element={<FacultyTimetablePage />} />
                  <Route path="leaves" element={<MyLeavesPage />} />
                  <Route path="leaves/apply" element={<ApplyLeavePage />} />
                  <Route path="leaves/history" element={<MyLeavesPage historyMode />} />
                  <Route path="substitutions" element={<MySubstitutionsPage />} />
                  <Route path="reports" element={<FacultyReportsPage />} />
                  <Route path="notifications" element={<NotificationsPage />} />
                  <Route path="notifications/settings" element={<NotificationSettingsPage />} />
                </Route>
              </Route>

              {/* Student Routes */}
              <Route element={<ProtectedRoute allowedRoles={['STUDENT']} />}>
                <Route path="/student" element={<StudentLayout />}>
                  <Route index element={<StudentDashboardPage />} />
                  <Route path="timetable" element={<StudentTimetablePage />} />
                  <Route path="reports/new" element={<ReportClassIssuePage />} />
                  <Route path="reports" element={<MyReportsPage />} />
                  <Route path="reports/history" element={<MyReportsPage historyMode />} />
                  <Route path="notifications" element={<NotificationsPage />} />
                  <Route path="notifications/settings" element={<NotificationSettingsPage />} />
                </Route>
              </Route>

              <Route path="*" element={<Navigate to="/login" replace />} />
            </Routes>
            </BrowserRouter>
          </NotificationSocketProvider>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  )
}

export default App

import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertCircle,
  CheckCircle2,
  GraduationCap,
  Lock,
  ShieldCheck,
  User,
  UserPlus,
  Users,
} from 'lucide-react'
import { useForm, useWatch } from 'react-hook-form'
import { Navigate, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { getDashboardPathForRole, useAuth } from '@/context/auth-context'
import { extractApiErrorMessage } from '@/services/api'
import { authService } from '@/services/authService'
import type { UserRole } from '@/types/api'

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
})

const registerSchema = z.object({
  full_name: z.string().min(2, 'Full name must be at least 2 characters').max(150),
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters').max(128),
  department_id: z.string(),
  custom_department: z.string().max(150),
  register_number: z.string().max(40),
  current_year: z.number().int().min(1).max(4),
  section: z.string().max(10),
})

type LoginFormValues = z.infer<typeof loginSchema>
type RegisterFormValues = z.infer<typeof registerSchema>

interface LoginPageProps {
  defaultRole?: UserRole
}

const PORTAL_META: Record<
  UserRole,
  { label: string; path: string; subtitle: string; icon: typeof ShieldCheck }
> = {
  HOD: {
    label: 'HOD / Admin',
    path: '/login/admin',
    subtitle: 'Department heads and institutional administrators',
    icon: ShieldCheck,
  },
  FACULTY: {
    label: 'Faculty',
    path: '/login/faculty',
    subtitle: 'Teaching staff and department faculty members',
    icon: Users,
  },
  STUDENT: {
    label: 'Student',
    path: '/login/student',
    subtitle: 'Enrolled students across academic departments',
    icon: User,
  },
}

const CUSTOM_DEPT_VALUE = '__custom__'

export function LoginPage({ defaultRole = 'HOD' }: LoginPageProps) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { authData, isAuthenticated, login } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [serverError, setServerError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const selectedRole = defaultRole

  const { data: departments = [] } = useQuery({
    queryKey: ['public-departments'],
    queryFn: () => authService.listDepartments(),
  })

  const loginForm = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: '',
      password: '',
    },
  })

  const registerForm = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      full_name: '',
      email: '',
      password: '',
      department_id: departments[0]?.id ?? CUSTOM_DEPT_VALUE,
      custom_department: '',
      register_number: '',
      current_year: 1,
      section: '',
    },
  })

  const selectedDeptId = useWatch({
    control: registerForm.control,
    name: 'department_id',
  })
  const selectedCurrentYear = useWatch({
    control: registerForm.control,
    name: 'current_year',
  })
  const selectedCustomDept = useWatch({
    control: registerForm.control,
    name: 'custom_department',
  })
  const selectedSection = useWatch({
    control: registerForm.control,
    name: 'section',
  })
  const showCustomDeptInput =
    departments.length === 0 || selectedDeptId === CUSTOM_DEPT_VALUE || selectedDeptId === ''

  const {
    data: academicPreview,
    isLoading: previewLoading,
    error: previewError,
  } = useQuery({
    queryKey: ['student-academic-preview', selectedCurrentYear],
    queryFn: () => authService.getStudentAcademicPreview(selectedCurrentYear || 1),
    enabled: mode === 'register' && selectedRole === 'STUDENT',
    retry: false,
  })

  if (isAuthenticated && authData) {
    return <Navigate to={getDashboardPathForRole(authData.user.role)} replace />
  }

  const handleRoleSwitch = (role: UserRole) => {
    setServerError(null)
    setSuccessMessage(null)
    registerForm.clearErrors()
    loginForm.clearErrors()
    navigate(PORTAL_META[role].path, { replace: true })
  }

  const handleModeSwitch = (nextMode: 'login' | 'register') => {
    setMode(nextMode)
    setServerError(null)
    setSuccessMessage(null)
    if (nextMode === 'register') {
      registerForm.reset({
        full_name: '',
        email: '',
        password: '',
        department_id: departments[0]?.id ?? CUSTOM_DEPT_VALUE,
        custom_department: '',
        register_number: '',
        current_year: 1,
        section: '',
      })
    }
  }

  const onLoginSubmit = async (values: LoginFormValues) => {
    setServerError(null)
    setSuccessMessage(null)
    try {
      const profile = await login({
        email: values.email.trim(),
        password: values.password,
        expected_role: selectedRole,
      })
      navigate(getDashboardPathForRole(profile.user.role), { replace: true })
    } catch (error) {
      setServerError(
        extractApiErrorMessage(error, 'Sign in failed. Please check your credentials.')
      )
    }
  }

  const onRegisterSubmit = async (values: RegisterFormValues) => {
    setServerError(null)
    setSuccessMessage(null)

    const usingCustomDept =
      departments.length === 0 ||
      values.department_id === CUSTOM_DEPT_VALUE ||
      !values.department_id

    if (usingCustomDept && values.custom_department.trim().length < 2) {
      registerForm.setError('custom_department', {
        type: 'manual',
        message: 'Enter a department name (at least 2 characters)',
      })
      return
    }

    if (selectedRole === 'STUDENT' && values.register_number.trim().length < 3) {
      registerForm.setError('register_number', {
        type: 'manual',
        message: 'Register number is required (at least 3 characters)',
      })
      return
    }

    if (selectedRole === 'STUDENT' && !values.section.trim()) {
      registerForm.setError('section', {
        type: 'manual',
        message: 'Section is required for student accounts',
      })
      return
    }

    try {
      const response = await authService.register({
        role: selectedRole,
        full_name: values.full_name.trim(),
        email: values.email.trim(),
        password: values.password,
        department_id: usingCustomDept ? undefined : values.department_id,
        department_name: usingCustomDept ? values.custom_department.trim() : undefined,
        register_number:
          selectedRole === 'STUDENT' ? values.register_number.trim().toUpperCase() : undefined,
        current_year: selectedRole === 'STUDENT' ? values.current_year : undefined,
        section: selectedRole === 'STUDENT' ? values.section.trim().toUpperCase() : undefined,
      })

      await queryClient.invalidateQueries({ queryKey: ['public-departments'] })
      setMode('login')
      setSuccessMessage(
        `${response.message} Sign in with ${response.user.email} and your password.`
      )
      loginForm.reset({
        email: response.user.email,
        password: '',
      })
    } catch (error) {
      setServerError(
        extractApiErrorMessage(error, 'Unable to create account. Please verify your details.')
      )
    }
  }

  const ActiveIcon = PORTAL_META[selectedRole].icon

  return (
    <div className="flex min-h-screen flex-col justify-center bg-[#F5F7FA] px-4 py-12 sm:px-6">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-[#142B4A] text-white shadow-sm">
            <GraduationCap className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-[#172033]">
            StaffFlow Academic Platform
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Select your role portal to sign in or create an account.
          </p>
        </div>

        <div className="overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-sm">
          <div className="grid grid-cols-3 border-b border-[#E2E8F0] bg-[#F8FAFC] p-1">
            {(['HOD', 'FACULTY', 'STUDENT'] as UserRole[]).map((role) => {
              const meta = PORTAL_META[role]
              const isSelected = selectedRole === role
              return (
                <button
                  key={role}
                  type="button"
                  onClick={() => handleRoleSwitch(role)}
                  className={`rounded-lg px-3 py-2 text-xs font-semibold transition-colors cursor-pointer ${
                    isSelected
                      ? 'bg-[#142B4A] text-white shadow-xs'
                      : 'text-[#475569] hover:bg-white hover:text-[#172033]'
                  }`}
                >
                  {meta.label}
                </button>
              )
            })}
          </div>

          <div className="p-6 sm:p-7">
            <div className="mb-4 flex items-center gap-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#EFF6FF] text-[#2563EB]">
                <ActiveIcon className="h-4 w-4" />
              </div>
              <div>
                <p className="text-xs font-semibold text-[#172033]">
                  {PORTAL_META[selectedRole].label} Portal
                </p>
                <p className="text-[11px] text-[#64748B]">
                  {PORTAL_META[selectedRole].subtitle}
                </p>
              </div>
            </div>

            {/* Sign In / Create Account Switcher */}
            <div className="mb-5 grid grid-cols-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
              <button
                type="button"
                onClick={() => handleModeSwitch('login')}
                className={`rounded-md py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                  mode === 'login'
                    ? 'bg-white text-[#172033] shadow-xs'
                    : 'text-[#64748B] hover:text-[#172033]'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => handleModeSwitch('register')}
                className={`rounded-md py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                  mode === 'register'
                    ? 'bg-white text-[#2563EB] shadow-xs'
                    : 'text-[#64748B] hover:text-[#172033]'
                }`}
              >
                Create Account
              </button>
            </div>

            {successMessage && (
              <div
                role="status"
                className="mb-4 flex items-start gap-2.5 rounded-lg border border-[#BBF7D0] bg-[#F0FDF4] px-3.5 py-2.5 text-xs text-[#166534]"
              >
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#16A34A]" />
                <span>{successMessage}</span>
              </div>
            )}

            {serverError && (
              <div
                role="alert"
                className="mb-4 flex items-start gap-2.5 rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-xs text-[#991B1B]"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" />
                <span>{serverError}</span>
              </div>
            )}

            {mode === 'login' ? (
              <form
                onSubmit={loginForm.handleSubmit(onLoginSubmit)}
                className="space-y-4"
                noValidate
              >
                <div className="space-y-1.5">
                  <Label htmlFor="login-email">Email ID</Label>
                  <Input
                    id="login-email"
                    type="email"
                    autoComplete="email"
                    placeholder="name@university.edu"
                    {...loginForm.register('email')}
                  />
                  {loginForm.formState.errors.email && (
                    <p className="text-xs text-[#DC2626]">
                      {loginForm.formState.errors.email.message}
                    </p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="login-password">Password</Label>
                  <Input
                    id="login-password"
                    type="password"
                    autoComplete="current-password"
                    placeholder="Enter your password"
                    {...loginForm.register('password')}
                  />
                  {loginForm.formState.errors.password && (
                    <p className="text-xs text-[#DC2626]">
                      {loginForm.formState.errors.password.message}
                    </p>
                  )}
                </div>

                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  className="w-full"
                  disabled={loginForm.formState.isSubmitting}
                >
                  <Lock className="h-4 w-4" />
                  {loginForm.formState.isSubmitting
                    ? 'Signing in...'
                    : `Sign in to ${PORTAL_META[selectedRole].label}`}
                </Button>
              </form>
            ) : (
              <form
                onSubmit={registerForm.handleSubmit(onRegisterSubmit)}
                className="space-y-3.5"
                noValidate
              >
                <div className="space-y-1.5">
                  <Label htmlFor="reg-name">Full Name</Label>
                  <Input
                    id="reg-name"
                    type="text"
                    autoComplete="name"
                    placeholder="Enter your full name"
                    {...registerForm.register('full_name')}
                  />
                  {registerForm.formState.errors.full_name && (
                    <p className="text-xs text-[#DC2626]">
                      {registerForm.formState.errors.full_name.message}
                    </p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-email">Email ID</Label>
                  <Input
                    id="reg-email"
                    type="email"
                    autoComplete="email"
                    placeholder="you@university.edu"
                    {...registerForm.register('email')}
                  />
                  {registerForm.formState.errors.email && (
                    <p className="text-xs text-[#DC2626]">
                      {registerForm.formState.errors.email.message}
                    </p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-password">Password</Label>
                  <Input
                    id="reg-password"
                    type="password"
                    autoComplete="new-password"
                    placeholder="Minimum 8 characters"
                    {...registerForm.register('password')}
                  />
                  {registerForm.formState.errors.password && (
                    <p className="text-xs text-[#DC2626]">
                      {registerForm.formState.errors.password.message}
                    </p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-dept">Department</Label>
                  {departments.length > 0 && (
                    <Select id="reg-dept" {...registerForm.register('department_id')}>
                      {departments.map((dept) => (
                        <option key={dept.id} value={dept.id}>
                          {dept.code} — {dept.name}
                        </option>
                      ))}
                      <option value={CUSTOM_DEPT_VALUE}>Other / Enter new department</option>
                    </Select>
                  )}
                  {showCustomDeptInput && (
                    <Input
                      id="reg-custom-dept"
                      type="text"
                      placeholder="Enter department name (e.g. Computer Science)"
                      {...registerForm.register('custom_department')}
                    />
                  )}
                  {registerForm.formState.errors.custom_department && (
                    <p className="text-xs text-[#DC2626]">
                      {registerForm.formState.errors.custom_department.message}
                    </p>
                  )}
                </div>

                {selectedRole === 'STUDENT' && (
                  <div className="space-y-3.5">
                    <div className="space-y-1.5">
                      <Label htmlFor="reg-number">Register Number</Label>
                      <Input
                        id="reg-number"
                        type="text"
                        placeholder="e.g. 24CSE045"
                        maxLength={40}
                        {...registerForm.register('register_number')}
                      />
                      {registerForm.formState.errors.register_number && (
                        <p className="text-xs text-[#DC2626]">
                          {registerForm.formState.errors.register_number.message}
                        </p>
                      )}
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <div className="space-y-1.5">
                        <Label htmlFor="reg-year">Current Year of Study</Label>
                        <Select
                          id="reg-year"
                          value={String(selectedCurrentYear ?? 1)}
                          onChange={(e) =>
                            registerForm.setValue('current_year', Number(e.target.value), {
                              shouldValidate: true,
                            })
                          }
                        >
                          <option value="1">1st Year</option>
                          <option value="2">2nd Year</option>
                          <option value="3">3rd Year</option>
                          <option value="4">4th Year</option>
                        </Select>
                      </div>

                      <div className="space-y-1.5">
                        <Label htmlFor="reg-section">Section</Label>
                        <Input
                          id="reg-section"
                          type="text"
                          placeholder="e.g. A"
                          maxLength={10}
                          {...registerForm.register('section')}
                        />
                        {registerForm.formState.errors.section && (
                          <p className="text-xs text-[#DC2626]">
                            {registerForm.formState.errors.section.message}
                          </p>
                        )}
                      </div>
                    </div>

                    <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs">
                      <p className="font-semibold text-[#142B4A]">
                        Automatic Academic Summary (Read-Only)
                      </p>
                      {previewLoading ? (
                        <p className="mt-1.5 text-[#64748B]">
                          Calculating batch &amp; semester from HOD configuration...
                        </p>
                      ) : previewError ? (
                        <p className="mt-1.5 text-[#DC2626]">
                          {extractApiErrorMessage(
                            previewError,
                            'Academic year or semester configuration is incomplete.'
                          )}
                        </p>
                      ) : academicPreview ? (
                        <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1.5 text-[11px] text-[#475569]">
                          <div>
                            Course Duration:{' '}
                            <span className="font-semibold text-[#172033]">
                              {academicPreview.course_duration_years} Years
                            </span>
                          </div>
                          <div>
                            Current Year:{' '}
                            <span className="font-semibold text-[#172033]">
                              Year {academicPreview.current_year}
                            </span>
                          </div>
                          <div>
                            Admission Batch:{' '}
                            <span className="font-semibold text-[#172033]">
                              {academicPreview.admission_year}
                            </span>
                          </div>
                          <div>
                            Graduation Batch:{' '}
                            <span className="font-semibold text-[#172033]">
                              {academicPreview.graduation_year}
                            </span>
                          </div>
                          <div>
                            Batch Academic Year:{' '}
                            <span className="font-semibold text-[#2563EB]">
                              {academicPreview.batch_academic_year}
                            </span>
                          </div>
                          <div>
                            Academic Session:{' '}
                            <span className="font-semibold text-[#172033]">
                              {academicPreview.academic_year_name}
                            </span>
                          </div>
                          <div>
                            Current Semester:{' '}
                            <span className="font-semibold text-[#172033]">
                              {academicPreview.semester_name}
                            </span>
                          </div>
                          <div>
                            Dept / Section:{' '}
                            <span className="font-semibold text-[#172033]">
                              {(showCustomDeptInput
                                ? selectedCustomDept.trim()
                                : departments.find((d) => d.id === selectedDeptId)?.code) || '—'}{' '}
                              {selectedSection.trim()
                                ? `/ Sec ${selectedSection.trim().toUpperCase()}`
                                : ''}
                            </span>
                          </div>
                        </div>
                      ) : null}
                    </div>
                  </div>
                )}

                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  className="w-full"
                  disabled={
                    registerForm.formState.isSubmitting ||
                    (selectedRole === 'STUDENT' && Boolean(previewError))
                  }
                >
                  <UserPlus className="h-4 w-4" />
                  {registerForm.formState.isSubmitting
                    ? 'Creating account...'
                    : `Create ${PORTAL_META[selectedRole].label} Account`}
                </Button>
              </form>
            )}
          </div>
        </div>

        <p className="mt-5 text-center text-xs text-[#64748B]">
          Role-specific portals enforce strict credential and permission verification.
        </p>
      </div>
    </div>
  )
}

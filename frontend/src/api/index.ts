import request from '@/utils/request'
import axios from 'axios'

export const api = {
  // admin
  createTeacher: (data: any) => request.post('/admin/teachers', data),
  listUsers: (params: any) => request.get('/admin/users', { params }),
  patchUser: (id: number, data: any) => request.patch(`/admin/users/${id}`, data),
  adminListClasses: () => request.get('/admin/classes'),
  adminCreateClass: (data: any) => request.post('/admin/classes', data),
  adminUpdateClass: (id: number, data: any) => request.patch(`/admin/classes/${id}`, data),
  getMe: () => request.get('/users/me'),
  updateMe: (data: any) => request.patch('/users/me', data),
  myInterviewAnalytics: (params?: { limit?: number }) =>
    request.get('/users/me/interview-analytics', { params }),

  // teacher
  listClasses: () => request.get('/teacher/classes'),
  createClass: (data: any) => request.post('/teacher/classes', data),
  updateClass: (id: number, data: any) => request.patch(`/teacher/classes/${id}`, data),
  createStudent: (classId: number, data: any) => request.post(`/teacher/classes/${classId}/students`, data),
  listStudents: (classId: number) => request.get(`/teacher/classes/${classId}/students`),
  importStudents: (classId: number, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request.post(`/teacher/classes/${classId}/students/import`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
    })
  },
  downloadStudentImportTemplate: async () => {
    const token = localStorage.getItem('access_token')
    const res = await axios.get('/api/v1/teacher/students/import-template', {
      responseType: 'blob',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    const blob = new Blob([res.data], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = '学员导入模板.xlsx'
    a.click()
    URL.revokeObjectURL(url)
  },
  patchStudent: (id: number, data: any) => request.patch(`/teacher/students/${id}`, data),
  studentInterviews: (id: number) => request.get(`/teacher/students/${id}/interviews`),
  studentInterviewAnalytics: (id: number, params?: any) =>
    request.get(`/teacher/students/${id}/interview-analytics`, { params }),
  studentDetail: (id: number) => request.get(`/teacher/students/${id}`),
  studentResume: (id: number) => request.get(`/teacher/students/${id}/resume`),
  listStudentResumes: () => request.get('/teacher/student-resumes'),
  scoreResumeOptimization: (resumeId: number, data: { score: number; comment?: string }) =>
    request.patch(`/teacher/resumes/${resumeId}/opt-score`, data),
  teacherComment: (reportId: number, teacher_comment: string) =>
    request.patch(`/reports/${reportId}/teacher-comment`, { teacher_comment }),

  // resume
  uploadResume: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request.post('/resume/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    })
  },
  parseResumeStatus: (id: number) => request.get(`/resume/parse-status/${id}`),
  currentResume: () => request.get('/resume/current'),
  deleteResume: (id: number) => request.delete(`/resume/${id}`),
  listPositionTemplates: () => request.get('/resume/position-templates'),
  reviewResume: (id?: number, position?: string) => {
    const body = position ? { position } : {}
    return id
      ? request.post(`/resume/${id}/review`, body)
      : request.post('/resume/review', body)
  },

  // teacher resume templates
  listResumeTemplates: () => request.get('/teacher/resume-templates'),
  uploadResumeTemplate: (
    file: File,
    data: { position: string; title?: string; class_id?: number },
  ) => {
    const form = new FormData()
    form.append('file', file)
    form.append('position', data.position)
    if (data.title) form.append('title', data.title)
    if (data.class_id != null) form.append('class_id', String(data.class_id))
    return request.post('/teacher/resume-templates', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 180000,
    })
  },
  setResumeTemplateActive: (id: number, active = true) =>
    request.patch(`/teacher/resume-templates/${id}/active`, null, { params: { active } }),
  deleteResumeTemplate: (id: number) => request.delete(`/teacher/resume-templates/${id}`),

  // interview
  createInterview: (data: any) => request.post('/interviews', data, { timeout: 60000 }),
  listInterviews: (params?: any) => request.get('/interviews', { params }),
  interviewDetail: (id: number) => request.get(`/interviews/${id}`),
  currentQuestion: (id: number) => request.get(`/interviews/${id}/current`),
  startInterview: (id: number) => request.post(`/interviews/${id}/start`),
  submitAnswer: (id: number, data: any) => request.post(`/interviews/${id}/answers`, data),
  prevQuestion: (id: number, data: any) => request.post(`/interviews/${id}/prev`, data),
  finishInterview: (id: number) => request.post(`/interviews/${id}/finish`),
  leaveInterview: (id: number) => request.post(`/interviews/${id}/leave`),
  rescoreInterview: (id: number) => request.post(`/interviews/${id}/rescore`),
  getReport: (id: number) => request.get(`/interviews/${id}/report`),
}

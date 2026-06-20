import request from './request.js'

export function getDashboard() {
  return request.get('/dashboard')
}

export function getAttendanceStats(params) {
  return request.get('/dashboard/attendance', { params })
}

export function getStudentAttendanceDetail(studentId, params) {
  return request.get(`/dashboard/attendance/${studentId}`, { params })
}

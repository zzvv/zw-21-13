<template>
  <div class="dashboard">
    <el-row :gutter="16">
      <el-col :span="6" v-for="item in statCards" :key="item.label">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value" :style="{ color: item.color }">{{ item.value }}</div>
          <div class="stat-label">{{ item.label }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="mt-16">
      <el-col :span="12">
        <el-card>
          <template #header>今日排课</template>
          <el-table :data="weeklySchedule" size="small">
            <el-table-column prop="course.name" label="课程" />
            <el-table-column prop="teacher.name" label="教师" width="100" />
            <el-table-column prop="classroom.name" label="教室" width="100" />
            <el-table-column label="时间" width="120">
              <template #default="{ row }">{{ row.start_time }} - {{ row.end_time }}</template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header>最近上课记录</template>
          <el-table :data="recentLessons" size="small">
            <el-table-column prop="enrollment.student.name" label="学员" />
            <el-table-column prop="enrollment.course.name" label="课程" />
            <el-table-column prop="lesson_date" label="日期" width="110">
              <template #default="{ row }">{{ fmtDate(row.lesson_date) }}</template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 'attended' ? 'success' : 'danger'" size="small">{{ row.status === 'attended' ? '出勤' : '缺勤' }}</el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="mt-16">
      <el-col :span="24">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>学员出勤率统计</span>
              <div class="filters">
                <el-select v-model="filterCourse" placeholder="选择课程" clearable style="width: 180px; margin-right: 12px;">
                  <el-option v-for="c in courses" :key="c.id" :label="c.name" :value="c.id" />
                </el-select>
                <el-select v-model="filterMonth" placeholder="选择月份" clearable style="width: 140px;">
                  <el-option v-for="m in months" :key="m.value" :label="m.label" :value="m.value" />
                </el-select>
                <el-button type="primary" size="small" @click="loadAttendance">查询</el-button>
              </div>
            </div>
          </template>
          <el-table :data="attendanceList" size="small" border>
            <el-table-column prop="course_name" label="课程" width="150" />
            <el-table-column prop="student_name" label="学员" width="100">
              <template #default="{ row }">
                <span class="clickable" @click="openStudentDetail(row.student_id)">{{ row.student_name }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="parent_name" label="家长" width="100" />
            <el-table-column prop="scheduled_lessons" label="应上课" width="80" align="center" />
            <el-table-column prop="attended_lessons" label="出勤" width="80" align="center" />
            <el-table-column prop="absent_lessons" label="缺勤" width="80" align="center" />
            <el-table-column prop="leave_lessons" label="请假" width="80" align="center" />
            <el-table-column prop="attendance_rate" label="出勤率" width="100" align="center">
              <template #default="{ row }">
                <span :style="{ color: getRateColor(row.attendance_rate) }">{{ row.attendance_rate }}%</span>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="mt-16">
      <el-col :span="12">
        <el-card>
          <template #header>待修乐器提醒</template>
          <el-table :data="lowStockInstruments" size="small">
            <el-table-column prop="name" label="乐器" />
            <el-table-column prop="brand" label="品牌" width="100" />
            <el-table-column prop="model" label="型号" width="120" />
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag type="danger" size="small">维修中</el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header>快捷入口</template>
          <div class="quick-actions">
            <el-button type="primary" @click="$router.push('/students')">新增学员</el-button>
            <el-button type="success" @click="$router.push('/enrollments')">报名登记</el-button>
            <el-button type="warning" @click="$router.push('/lesson-records')">记上课</el-button>
            <el-button type="info" @click="$router.push('/schedules')">排课表</el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-dialog v-model="detailDialogVisible" :title="detailTitle" width="600px">
      <el-form :model="studentDetail" label-width="100px">
        <el-form-item label="学员姓名">
          <el-input :value="studentDetail.name" disabled />
        </el-form-item>
        <el-form-item label="家长姓名">
          <el-input :value="studentDetail.parent_name" disabled />
        </el-form-item>
      </el-form>
      <div style="margin-top: 16px;">
        <el-table :data="studentRecords" size="small" border>
          <el-table-column prop="course_name" label="课程" width="150" />
          <el-table-column prop="lesson_date" label="上课日期" width="110">
            <template #default="{ row }">{{ fmtDate(row.lesson_date) }}</template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="90">
            <template #default="{ row }">
              <el-tag :type="getStatusType(row.status)" size="small">{{ getStatusText(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="content" label="上课内容" />
          <el-table-column prop="homework" label="作业" width="120" />
          <el-table-column prop="leave_reason" label="请假原因" />
        </el-table>
      </div>
      <template #footer>
        <el-button @click="detailDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getDashboard, getAttendanceStats, getStudentAttendanceDetail } from '../api/dashboard.js'
import { listCourses } from '../api/course.js'

const statCards = ref([])
const weeklySchedule = ref([])
const recentLessons = ref([])
const lowStockInstruments = ref([])

const courses = ref([])
const attendanceList = ref([])
const filterCourse = ref('')
const filterMonth = ref('')
const months = ref([])

const detailDialogVisible = ref(false)
const studentDetail = ref({})
const studentRecords = ref([])
const detailTitle = ref('')

function fmtDate(d) {
  if (!d) return '-'
  return d.split('T')[0]
}

function getRateColor(rate) {
  if (rate >= 90) return '#67c23a'
  if (rate >= 70) return '#e6a23c'
  return '#f56c6c'
}

function getStatusType(status) {
  if (status === 'attended') return 'success'
  if (status === 'absent') return 'danger'
  if (status === 'leave') return 'warning'
  return 'info'
}

function getStatusText(status) {
  if (status === 'attended') return '出勤'
  if (status === 'absent') return '缺勤'
  if (status === 'leave') return '请假'
  return '未上课'
}

function initMonths() {
  const m = []
  for (let i = 1; i <= 12; i++) {
    m.push({ value: i, label: `${i}月` })
  }
  months.value = m
  const today = new Date()
  filterMonth.value = today.getMonth() + 1
}

async function loadAttendance() {
  const params = {}
  if (filterCourse.value) params.course_id = filterCourse.value
  if (filterMonth.value) params.month = filterMonth.value
  const data = await getAttendanceStats(params)
  attendanceList.value = data.attendance || []
}

async function openStudentDetail(studentId) {
  const params = {}
  if (filterMonth.value) params.month = filterMonth.value
  const data = await getStudentAttendanceDetail(studentId, params)
  studentDetail.value = data.student || {}
  studentRecords.value = data.records || []
  detailTitle.value = `${studentDetail.value.name || ''}的上课记录明细`
  detailDialogVisible.value = true
}

onMounted(async () => {
  initMonths()
  
  const [dashboardData, coursesData] = await Promise.all([
    getDashboard(),
    listCourses()
  ])
  
  const s = dashboardData.stats
  statCards.value = [
    { label: '学员总数', value: s.total_students, color: '#409eff' },
    { label: '教师总数', value: s.total_teachers, color: '#67c23a' },
    { label: '课程总数', value: s.total_courses, color: '#e6a23c' },
    { label: '在报学员', value: s.active_enrollments, color: '#409eff' },
    { label: '今日课程', value: s.today_lessons, color: '#67c23a' },
    { label: '待考考级', value: s.pending_exams, color: '#f56c6c' },
    { label: '待修乐器', value: s.low_stock_instruments, color: '#909399' },
    { label: '本月营收', value: '¥' + (s.monthly_revenue || 0).toFixed(2), color: '#f56c6c' },
  ]
  weeklySchedule.value = dashboardData.weekly_schedule || []
  recentLessons.value = dashboardData.recent_lessons || []
  lowStockInstruments.value = dashboardData.low_stock_instruments || []
  
  courses.value = coursesData || []
  await loadAttendance()
})
</script>

<style scoped>
.stat-card { text-align: center; }
.stat-value { font-size: 24px; font-weight: 700; }
.stat-label { font-size: 13px; color: #666; margin-top: 6px; }
.mt-16 { margin-top: 16px; }
.quick-actions { display: flex; gap: 12px; flex-wrap: wrap; }

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}

.filters {
  display: flex;
  align-items: center;
}

.clickable {
  cursor: pointer;
  color: #409eff;
  text-decoration: underline;
}

.clickable:hover {
  color: #66b1ff;
}
</style>

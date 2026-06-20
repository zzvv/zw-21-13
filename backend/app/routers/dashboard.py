from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta
from sqlalchemy import func
from typing import Optional, List
from app.core.database import get_db
from app.models.models import Student, Teacher, Course, Enrollment, LessonRecord, ExamRecord, Instrument, CourseSchedule, User
from app.routers.auth import get_current_user

router = APIRouter()


def calculate_scheduled_lessons(schedule: CourseSchedule, month_start: date, month_end: date, enrollment_date: date) -> int:
    schedule_start = max(schedule.start_date, month_start, enrollment_date)
    if schedule.end_date:
        schedule_end = min(schedule.end_date, month_end)
    else:
        schedule_end = month_end
    
    if schedule_start > schedule_end:
        return 0
    
    count = 0
    current_date = schedule_start
    while current_date <= schedule_end:
        if current_date.weekday() == schedule.weekday:
            count += 1
        current_date += timedelta(days=1)
    
    return count

@router.get("")
def dashboard(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    total_students = db.query(Student).count()
    total_teachers = db.query(Teacher).filter(Teacher.is_active == True).count()
    total_courses = db.query(Course).filter(Course.is_active == True).count()
    active_enrollments = db.query(Enrollment).filter(Enrollment.status == "active").count()

    today = date.today()
    today_weekday = today.weekday()
    today_lessons = db.query(LessonRecord).filter(LessonRecord.lesson_date == today).count()

    upcoming_exams = db.query(ExamRecord).filter(ExamRecord.exam_date >= today, ExamRecord.exam_date <= today + timedelta(days=30)).count()
    low_stock = db.query(Instrument).filter(Instrument.status == "repair").count()

    month_start = today.replace(day=1)
    revenue = db.query(func.coalesce(func.sum(Enrollment.amount), 0)).filter(Enrollment.created_at >= month_start).scalar()

    weekly_schedule = db.query(CourseSchedule).filter(
        CourseSchedule.is_active == True,
        CourseSchedule.weekday == today_weekday
    ).order_by(CourseSchedule.start_time).all()

    recent_lessons = db.query(LessonRecord).order_by(LessonRecord.created_at.desc()).limit(5).all()
    low_stock_instruments = db.query(Instrument).filter(Instrument.status == "repair").order_by(Instrument.created_at.desc()).limit(5).all()

    return {
        "stats": {
            "total_students": total_students,
            "total_teachers": total_teachers,
            "total_courses": total_courses,
            "active_enrollments": active_enrollments,
            "today_lessons": today_lessons,
            "pending_exams": upcoming_exams,
            "low_stock_instruments": low_stock,
            "monthly_revenue": float(revenue or 0),
        },
        "weekly_schedule": weekly_schedule,
        "recent_lessons": recent_lessons,
        "low_stock_instruments": low_stock_instruments,
    }


@router.get("/attendance")
def attendance_stats(course_id: Optional[int] = None, month: Optional[int] = None, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    today = date.today()
    target_month = month if month else today.month
    target_year = today.year

    month_start = date(target_year, target_month, 1)
    if target_month == 12:
        month_end = date(target_year + 1, 1, 1) - timedelta(days=1)
    else:
        month_end = date(target_year, target_month + 1, 1) - timedelta(days=1)

    enrollments_query = db.query(Enrollment)\
        .join(Course, Enrollment.course_id == Course.id)\
        .join(CourseSchedule, Enrollment.schedule_id == CourseSchedule.id)\
        .filter(Enrollment.status == 'active')\
        .filter(CourseSchedule.is_active == True)

    if course_id:
        enrollments_query = enrollments_query.filter(Course.id == course_id)

    if current_user.role == 'parent':
        enrollments_query = enrollments_query.filter(
            Enrollment.student.has(parent_phone=current_user.phone)
        )
    elif current_user.role == 'teacher':
        teacher = db.query(Teacher).filter(Teacher.phone == current_user.phone).first()
        if not teacher:
            return {"attendance": []}
        enrollments_query = enrollments_query.filter(Course.teacher_id == teacher.id)

    enrollments = enrollments_query.all()

    student_attendance = {}
    for enrollment in enrollments:
        key = (enrollment.student_id, enrollment.course_id)
        if key not in student_attendance:
            schedule = enrollment.schedule
            scheduled_count = calculate_scheduled_lessons(
                schedule, month_start, month_end, enrollment.created_at.date()
            )
            
            attended_count = db.query(LessonRecord)\
                .filter(LessonRecord.enrollment_id == enrollment.id)\
                .filter(LessonRecord.lesson_date >= month_start)\
                .filter(LessonRecord.lesson_date <= month_end)\
                .filter(LessonRecord.status == 'attended')\
                .count()
            
            absent_count = db.query(LessonRecord)\
                .filter(LessonRecord.enrollment_id == enrollment.id)\
                .filter(LessonRecord.lesson_date >= month_start)\
                .filter(LessonRecord.lesson_date <= month_end)\
                .filter(LessonRecord.status == 'absent')\
                .count()
            
            leave_count = db.query(LessonRecord)\
                .filter(LessonRecord.enrollment_id == enrollment.id)\
                .filter(LessonRecord.lesson_date >= month_start)\
                .filter(LessonRecord.lesson_date <= month_end)\
                .filter(LessonRecord.status == 'leave')\
                .count()

            student_attendance[key] = {
                "student_id": enrollment.student.id,
                "student_name": enrollment.student.name,
                "parent_name": enrollment.student.parent_name,
                "course_id": enrollment.course.id,
                "course_name": enrollment.course.name,
                "scheduled_lessons": scheduled_count,
                "attended_lessons": attended_count,
                "absent_lessons": absent_count,
                "leave_lessons": leave_count,
                "attendance_rate": round((attended_count / scheduled_count) * 100, 1) if scheduled_count > 0 else 0,
            }

    attendance_list = sorted(student_attendance.values(), key=lambda x: (x['course_name'], x['student_name']))
    return {"attendance": attendance_list}


@router.get("/attendance/{student_id}")
def student_attendance_detail(student_id: int, month: Optional[int] = None, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    today = date.today()
    target_month = month if month else today.month
    target_year = today.year

    month_start = date(target_year, target_month, 1)
    if target_month == 12:
        month_end = date(target_year + 1, 1, 1) - timedelta(days=1)
    else:
        month_end = date(target_year, target_month + 1, 1) - timedelta(days=1)

    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="学员不存在")

    if current_user.role == 'parent':
        if student.parent_phone != current_user.phone:
            raise HTTPException(status_code=403, detail="无权查看该学员的出勤记录")
    elif current_user.role == 'teacher':
        teacher = db.query(Teacher).filter(Teacher.phone == current_user.phone).first()
        if not teacher:
            raise HTTPException(status_code=403, detail="未绑定有效教师资料，无法查看学员出勤记录")
        has_access = db.query(Enrollment)\
            .filter(Enrollment.student_id == student_id)\
            .join(Course, Enrollment.course_id == Course.id)\
            .filter(Course.teacher_id == teacher.id)\
            .count() > 0
        if not has_access:
            raise HTTPException(status_code=403, detail="无权查看该学员的出勤记录")

    enrollments_query = db.query(Enrollment)\
        .filter(Enrollment.student_id == student_id)\
        .filter(Enrollment.status == 'active')\
        .join(Course, Enrollment.course_id == Course.id)\
        .join(CourseSchedule, Enrollment.schedule_id == CourseSchedule.id)

    if current_user.role == 'teacher':
        teacher = db.query(Teacher).filter(Teacher.phone == current_user.phone).first()
        enrollments_query = enrollments_query.filter(Course.teacher_id == teacher.id)

    enrollments = enrollments_query.all()

    all_records = []
    for enrollment in enrollments:
        schedule = enrollment.schedule
        schedule_start = max(schedule.start_date, month_start, enrollment.created_at.date())
        if schedule.end_date:
            schedule_end = min(schedule.end_date, month_end)
        else:
            schedule_end = month_end

        if schedule_start > schedule_end:
            continue

        lesson_dates = []
        current_date = schedule_start
        while current_date <= schedule_end:
            if current_date.weekday() == schedule.weekday:
                lesson_dates.append(current_date)
            current_date += timedelta(days=1)

        lesson_records = db.query(LessonRecord)\
            .filter(LessonRecord.enrollment_id == enrollment.id)\
            .filter(LessonRecord.lesson_date >= month_start)\
            .filter(LessonRecord.lesson_date <= month_end)\
            .all()

        record_map = {r.lesson_date: r for r in lesson_records}

        for lesson_date in lesson_dates:
            record = record_map.get(lesson_date)
            all_records.append({
                "id": record.id if record else None,
                "lesson_date": lesson_date,
                "status": record.status if record else 'pending',
                "content": record.content if record else None,
                "homework": record.homework if record else None,
                "leave_reason": record.leave_reason if record else None,
                "course_name": enrollment.course.name,
            })

    all_records.sort(key=lambda x: x['lesson_date'], reverse=True)

    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "parent_name": student.parent_name,
        },
        "records": all_records,
    }

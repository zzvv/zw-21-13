from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta
from sqlalchemy import func, extract
from typing import Optional, List
from app.core.database import get_db
from app.models.models import Student, Teacher, Course, Enrollment, LessonRecord, ExamRecord, Instrument, CourseSchedule
from app.routers.auth import get_current_user

router = APIRouter()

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
def attendance_stats(course_id: Optional[int] = None, month: Optional[int] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    today = date.today()
    target_month = month if month else today.month
    target_year = today.year

    month_start = date(target_year, target_month, 1)
    if target_month == 12:
        month_end = date(target_year + 1, 1, 1) - timedelta(days=1)
    else:
        month_end = date(target_year, target_month + 1, 1) - timedelta(days=1)

    q = db.query(
        Student.id.label('student_id'),
        Student.name.label('student_name'),
        Student.parent_name.label('parent_name'),
        Course.id.label('course_id'),
        Course.name.label('course_name'),
        func.count(LessonRecord.id).label('total_lessons'),
        func.sum(func.cast(LessonRecord.status == 'attended', func.Integer)).label('attended_lessons'),
        func.sum(func.cast(LessonRecord.status == 'absent', func.Integer)).label('absent_lessons'),
    ).outerjoin(Enrollment, Student.id == Enrollment.student_id)\
     .outerjoin(Course, Enrollment.course_id == Course.id)\
     .outerjoin(LessonRecord, Enrollment.id == LessonRecord.enrollment_id)\
     .filter(Enrollment.status == 'active')

    if course_id:
        q = q.filter(Course.id == course_id)

    q = q.filter(
        (LessonRecord.lesson_date >= month_start) &
        (LessonRecord.lesson_date <= month_end)
    )

    q = q.group_by(Student.id, Student.name, Student.parent_name, Course.id, Course.name)\
         .order_by(Course.name, Student.name)

    results = q.all()

    attendance_list = []
    for row in results:
        total = row.total_lessons or 0
        attended = row.attended_lessons or 0
        rate = round((attended / total) * 100, 1) if total > 0 else 0
        attendance_list.append({
            "student_id": row.student_id,
            "student_name": row.student_name,
            "parent_name": row.parent_name,
            "course_id": row.course_id,
            "course_name": row.course_name,
            "total_lessons": total,
            "attended_lessons": attended,
            "absent_lessons": row.absent_lessons or 0,
            "attendance_rate": rate,
        })

    return {"attendance": attendance_list}


@router.get("/attendance/{student_id}")
def student_attendance_detail(student_id: int, month: Optional[int] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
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
        return {"error": "学员不存在"}

    records = db.query(
        LessonRecord.id,
        LessonRecord.lesson_date,
        LessonRecord.status,
        LessonRecord.content,
        LessonRecord.homework,
        Course.name.label('course_name'),
    ).join(Enrollment, LessonRecord.enrollment_id == Enrollment.id)\
     .join(Course, Enrollment.course_id == Course.id)\
     .filter(
        Enrollment.student_id == student_id,
        LessonRecord.lesson_date >= month_start,
        LessonRecord.lesson_date <= month_end
    )\
     .order_by(LessonRecord.lesson_date.desc())\
     .all()

    record_list = []
    for r in records:
        record_list.append({
            "id": r.id,
            "lesson_date": r.lesson_date,
            "status": r.status,
            "content": r.content,
            "homework": r.homework,
            "course_name": r.course_name,
        })

    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "parent_name": student.parent_name,
        },
        "records": record_list,
    }

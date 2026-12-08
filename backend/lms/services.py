
from .models import Enrollment, Lesson, LessonProgress


def update_progress(student, course):
    """Recalculate and save a student's progress for one course."""

    total = Lesson.objects.filter(
        module__course=course
    ).count()

    done = LessonProgress.objects.filter(
        student=student,
        lesson__module__course=course
    ).count()

    percent = round(done * 100 / total) if total else 0

    Enrollment.objects.filter(
        student=student,
        course=course
    ).update(
        progress_percentage=percent,
        is_completed=(total > 0 and done == total)
    )

    return percent

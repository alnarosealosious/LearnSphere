from django.contrib import admin
from .models import (Course, Module, Lesson, Material, Enrollment,  LessonProgress, Assignment, AssignmentSubmission,
                     Quiz, Question, QuizAttempt,  QuizAnswer, CourseReview
                     )


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'trainer', 'price', 'is_published', 'created_at')
    list_filter = ('category', 'is_published')
    search_fields = ('title', 'description')

@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'order')
    list_filter = ('course',)


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ('title', 'module', 'order', 'duration_minutes')
    list_filter = ('module__course',)


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ('title', 'lesson', 'uploaded_at')
    list_filter = ('lesson__module__course',)

@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):

    list_display = (
        'student',
        'course',
        'progress_percentage',
        'is_completed',
        'enrolled_at',
    )

    list_filter = ('course', 'is_completed')

    search_fields = (
        'student__username',
        'course__title',
    )

    readonly_fields = (
        'progress_percentage',
        'is_completed',
        'enrolled_at',
    )

@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):

    list_display = (
        'student',
        'lesson',
        'completed_at',
    )

    list_filter = (
        'lesson__module__course',
    )

    search_fields = (
        'student__username',
        'lesson__title',
    )

@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'course', 'module',
        'max_marks', 'due_date', 'created_at'
    )
    list_filter = ('course', 'module', 'due_date')
    search_fields = ('title', 'course__title')

@admin.register(AssignmentSubmission)
class AssignmentSubmissionAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'assignment',
        'student',
        'status',
        'marks_obtained',
        'submitted_at',
        'graded_at',
    )
    list_filter = (
        'status',
        'assignment__course',
        'submitted_at',
        'graded_at',
    )

    search_fields = (
        'student__username',
        'assignment__title',
    )

    readonly_fields = ('submitted_at',)

@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'course',
        'module',
        'duration_minutes',
        'pass_percentage',
        'max_attempts',
        'is_published',
        'created_at',
    )

    list_filter = (
        'course',
        'module',
        'is_published',
    )

    search_fields = (
        'title',
        'course__title',
    )

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'quiz',
        'order',
        'text',
        'correct_option',
        'marks',
    )

    list_filter = (
        'quiz__course',
        'quiz',
        'correct_option',
    )

    search_fields = (
        'text',
        'quiz__title',
    )

    ordering = ('quiz', 'order')


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = (
        'student',
        'quiz',
        'attempt_number',
        'score',
        'total_marks',
        'percentage',
        'result',
        'status',
    )

    list_filter = ('status', 'result', 'quiz__course')

    search_fields = ('student__username', 'quiz__title')


@admin.register(QuizAnswer)
class QuizAnswerAdmin(admin.ModelAdmin):
    list_display = (
        'attempt',
        'question',
        'selected_option',
        'is_correct',
        'marks_obtained',
    )

    list_filter = (
        'selected_option',
        'is_correct',
        'attempt__quiz',
    )

    search_fields = (
        'attempt__student__username',
        'question__text',
    )

@admin.register(CourseReview)
class CourseReviewAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'student',
        'course',
        'rating',
        'created_at',
        'updated_at',
    )

    list_filter = (
        'rating',
        'course',
        'created_at',
    )

    search_fields = (
        'student__username',
        'course__title',
        'comment',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )







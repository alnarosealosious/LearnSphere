from rest_framework.routers import DefaultRouter

from .views import (
    CourseViewSet,
    ModuleViewSet,
    LessonViewSet,
    MaterialViewSet,
    EnrollmentViewSet,
    LessonProgressViewSet,
    AssignmentViewSet,
    AssignmentSubmissionViewSet,
    QuizViewSet,
    QuestionViewSet,
    QuizAttemptViewSet,
    CourseReviewViewSet,
)

router = DefaultRouter()

router.register('modules', ModuleViewSet, basename='module')
router.register('lessons', LessonViewSet, basename='lesson')
router.register('materials', MaterialViewSet, basename='material')
router.register('enrollments', EnrollmentViewSet, basename='enrollment')
router.register('progress', LessonProgressViewSet, basename='progress')
router.register('assignments', AssignmentViewSet, basename='assignment')
router.register('submissions', AssignmentSubmissionViewSet, basename='submission')
router.register('quizzes', QuizViewSet, basename='quiz')
router.register('questions', QuestionViewSet, basename='question')
router.register('attempts', QuizAttemptViewSet, basename='attempt')
router.register('reviews', CourseReviewViewSet, basename='review')
# Course route must be registered last.
router.register('', CourseViewSet, basename='course')

urlpatterns = router.urls
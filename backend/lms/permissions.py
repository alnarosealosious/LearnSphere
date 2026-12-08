from rest_framework import permissions


def is_admin(user):
    """Check whether the user is an admin or superuser."""
    return user.is_authenticated and (
        user.is_superuser or user.role == 'admin'
    )


class IsTrainerOwnerOrReadOnly(permissions.BasePermission):
    """
    Students can read courses.
    Trainers can create courses and manage their own courses.
    Admins can manage all courses.
    """

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if request.method in permissions.SAFE_METHODS:
            return True

        return user.role == 'trainer' or is_admin(user)

    def has_object_permission(self, request, view, obj):
        user = request.user

        if request.method in permissions.SAFE_METHODS:
            return True

        if is_admin(user):
            return True

        return (
            user.role == 'trainer'
            and obj.trainer_id == user.id
        )


def get_course(obj):
    """Find the Course associated with a content object."""
    if hasattr(obj, 'quiz'):
        return obj.quiz.course

    if hasattr(obj, 'lesson'):
        return obj.lesson.module.course

    if hasattr(obj, 'course'):
        return obj.course

    if hasattr(obj, 'module') and obj.module is not None:
        return obj.module.course

    return None


class IsContentOwnerOrReadOnly(permissions.BasePermission):
    """
    Authenticated users can read permitted content.
    Trainers can manage content belonging to their own courses.
    Admins can manage all course content.
    """

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if request.method in permissions.SAFE_METHODS:
            return True

        return user.role == 'trainer' or is_admin(user)

    def has_object_permission(self, request, view, obj):
        user = request.user

        if request.method in permissions.SAFE_METHODS:
            return True

        if is_admin(user):
            return True

        course = get_course(obj)

        if course is None:
            return False

        return (
                user.role == 'trainer'
                and course.trainer_id == user.id
        )

class IsStudentOrReadOnly(permissions.BasePermission):
    """Logged-in users can read. Only students can create an enrollment."""

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if request.method in permissions.SAFE_METHODS:
            return True

        return request.method == 'POST' and user.role == 'student'

class IsTrainerOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated
            and (user.role == 'trainer' or is_admin(user))
        )

class IsStudentForReviewWrite(permissions.BasePermission):
    """
    Read for authenticated users.
    Write operations only for students.
    Students can modify only their own reviews.
    """

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if request.method in permissions.SAFE_METHODS:
            return True

        return user.role == 'student'

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True

        return obj.student_id == request.user.id
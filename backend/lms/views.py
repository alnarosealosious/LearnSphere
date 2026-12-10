from datetime import timedelta
from decimal import Decimal
from django.utils import timezone


from rest_framework.decorators import action
from django.db.models import Q,Avg,Count
from rest_framework.parsers import (
    JSONParser,
    MultiPartParser,
    FormParser,
)
from rest_framework.permissions import IsAuthenticated

from django.db import IntegrityError, transaction

from rest_framework import mixins, viewsets,status,filters
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.response import Response

from .models import (Course, Module, Lesson, Material, Enrollment,LessonProgress, Assignment,AssignmentSubmission,Quiz,
                     Question,QuizAttempt, QuizAnswer,CourseReview)

from .permissions import (
    IsTrainerOwnerOrReadOnly,
    IsContentOwnerOrReadOnly,
    IsStudentOrReadOnly,
    IsTrainerOrAdmin,
    IsStudentForReviewWrite,
    is_admin,
)

from .serializers import (
    CourseSerializer,
    ModuleSerializer,
    LessonSerializer,
    MaterialSerializer,
    EnrollmentSerializer,
    LessonProgressSerializer,
    AssignmentSerializer,
    AssignmentSubmissionSerializer,
    GradeSubmissionSerializer,
    QuizSerializer,
    TrainerQuestionSerializer,
    StudentQuestionSerializer,
    QuizAttemptSerializer,
    QuizSubmitSerializer,
    CourseReviewSerializer,
)
from .services import update_progress


class CourseViewSet(viewsets.ModelViewSet):

    serializer_class = CourseSerializer

    permission_classes = [IsTrainerOwnerOrReadOnly]

    parser_classes = [JSONParser, MultiPartParser, FormParser]

    # Search and ordering support
    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter
    ]

    search_fields = [
        'title',
        'description',
        'category'
    ]

    ordering_fields = [
        'created_at',
        'price',
        'title'
    ]

    def get_queryset(self):

        user = self.request.user

        courses = (
            Course.objects.select_related('trainer')
            .prefetch_related('modules__lessons__materials')
            .annotate(
                average_rating=Avg('reviews__rating'),
                review_count=Count('reviews', distinct=True)
            )
            .order_by('-created_at')
        )
        # Admin can access all courses.
        if is_admin(user):
            queryset = courses

        # Trainers can access published courses
        # and their own unpublished courses.
        elif user.role == 'trainer':
            queryset = courses.filter(
                Q(is_published=True) | Q(trainer=user)
            )

        # Students can access published courses only.
        else:
            queryset = courses.filter(
                is_published=True
            )

        # Category filtering
        category = self.request.query_params.get('category')

        if category:
            queryset = queryset.filter(
                category__iexact=category.strip()
            )

        return queryset

    def perform_create(self, serializer):

        serializer.save(trainer=self.request.user)


# =====================================================
# SHARED CONTENT VIEWSET
# =====================================================

class ContentViewSet(viewsets.ModelViewSet):
    """
    Shared logic for Module, Lesson and Material APIs.

    Handles:
    - Role-based content visibility.
    - Course ownership filtering.
    - Parent-object filtering through query parameters.
    """

    permission_classes = [IsContentOwnerOrReadOnly]

    parser_classes = [JSONParser, MultiPartParser, FormParser]

    base_queryset = None

    course_lookup = ''

    filter_param = ''

    def get_queryset(self):

        user = self.request.user

        qs = self.base_queryset

        # Admin can access all content.
        if is_admin(user):
            pass

        # Trainers can access published content
        # and content belonging to their own courses.
        elif user.role == 'trainer':

            qs = qs.filter(
                Q(**{
                    f'{self.course_lookup}__is_published': True
                }) |
                Q(**{
                    f'{self.course_lookup}__trainer': user
                })
            )

        # Students can access published course content only.
        else:

            qs = qs.filter(
                **{
                    f'{self.course_lookup}__is_published': True,
                    f'{self.course_lookup}__enrollments__student': user,
                }
            )

        # Optional filtering using query parameters.
        # Example: ?course=1 or ?module=1
        value = self.request.query_params.get(self.filter_param)

        if value and value.isdigit():

            qs = qs.filter(
                **{
                    f'{self.filter_param}_id': value
                }
            )

        return qs


# =====================================================
# MODULE VIEWSET
# =====================================================

class ModuleViewSet(ContentViewSet):

    serializer_class = ModuleSerializer

    base_queryset = (
        Module.objects
        .select_related('course', 'course__trainer')
        .prefetch_related('lessons__materials')
        .order_by('course_id', 'order')
    )

    course_lookup = 'course'

    filter_param = 'course'


# =====================================================
# LESSON VIEWSET
# =====================================================

class LessonViewSet(ContentViewSet):

    serializer_class = LessonSerializer

    base_queryset = (
        Lesson.objects
        .select_related(
            'module',
            'module__course',
            'module__course__trainer'
        )
        .prefetch_related('materials')
        .order_by('module_id', 'order')
    )

    course_lookup = 'module__course'

    filter_param = 'module'


# =====================================================
# MATERIAL VIEWSET
# =====================================================

class MaterialViewSet(ContentViewSet):

    serializer_class = MaterialSerializer

    base_queryset = (
        Material.objects
        .select_related(
            'lesson',
            'lesson__module',
            'lesson__module__course',
            'lesson__module__course__trainer'
        )
        .order_by('-uploaded_at')
    )

    course_lookup = 'lesson__module__course'

    filter_param = 'lesson'


class AssignmentViewSet(ContentViewSet):
    serializer_class = AssignmentSerializer

    base_queryset = Assignment.objects.select_related(
        'course',
        'course__trainer',
        'module'
    )

    course_lookup = 'course'
    filter_param = 'course'


class EnrollmentViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Students can enroll in published courses.

    Students can view their own enrollments.
    Trainers can view enrollments in their courses.
    Admins can view all enrollments.
    """

    serializer_class = EnrollmentSerializer
    permission_classes = [IsStudentOrReadOnly]

    def get_queryset(self):
        user = self.request.user

        enrollments = Enrollment.objects.select_related(
            'student',
            'course',
            'course__trainer',
        ).order_by('-enrolled_at')

        # Admin can view all enrollments.
        if is_admin(user):
            return enrollments

        # Trainers can view enrollments in their own courses.
        if user.role == 'trainer':
            return enrollments.filter(course__trainer=user)

        # Students can view only their own enrollments.
        if user.role == 'student':
            return enrollments.filter(student=user)

        return enrollments.none()

    def perform_create(self, serializer):
        """
        Automatically assign the logged-in student
        and prevent duplicate enrollments.
        """

        try:
            with transaction.atomic():
                serializer.save(student=self.request.user)

        except IntegrityError:
            raise ValidationError({
                'course': [
                    'You are already enrolled in this course.'
                ]
            })


class LessonProgressViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Students can complete lessons and view their progress.
    Trainers can view progress in their own courses.
    Admins can view all lesson progress.
    """

    serializer_class = LessonProgressSerializer
    permission_classes = [IsStudentOrReadOnly]

    def get_queryset(self):
        user = self.request.user

        progress = LessonProgress.objects.select_related(
            'student',
            'lesson',
            'lesson__module',
            'lesson__module__course',
        )

        if is_admin(user):
            return progress

        if user.role == 'trainer':
            return progress.filter(
                lesson__module__course__trainer=user
            )

        if user.role == 'student':
            return progress.filter(student=user)

        return progress.none()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                progress = serializer.save(student=request.user)

        except IntegrityError:
            return Response(
                {
                    'lesson': [
                        'You have already completed this lesson.'
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        course = progress.lesson.module.course

        percent = update_progress(request.user, course)

        data = serializer.data
        data['course_progress'] = percent

        return Response(
            data,
            status=status.HTTP_201_CREATED,
        )


class AssignmentSubmissionViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Students submit and view their own work.
    Trainers view and grade submissions in their own courses.
    Admins can do both for all courses.
    """
    serializer_class = AssignmentSubmissionSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.action == 'grade':
            return [IsTrainerOrAdmin()]
        return [IsStudentOrReadOnly()]

    def get_queryset(self):
        user = self.request.user
        submissions = AssignmentSubmission.objects.select_related(
            'assignment', 'assignment__course', 'student'
        )

        if is_admin(user):
            pass
        elif user.role == 'trainer':
            submissions = submissions.filter(assignment__course__trainer=user)
        elif user.role == 'student':
            submissions = submissions.filter(student=user)
        else:
            return submissions.none()

        assignment = self.request.query_params.get('assignment')
        if assignment and assignment.isdigit():
            submissions = submissions.filter(assignment_id=assignment)
        return submissions

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(student=self.request.user)
        except IntegrityError:
            raise ValidationError({
                'assignment': ['You have already submitted this assignment.']
            })

    @action(detail=True, methods=['patch'])
    def grade(self, request, pk=None):
        submission = self.get_object()   # trainers only reach their own courses
        serializer = GradeSubmissionSerializer(
            submission, data=request.data,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            AssignmentSubmissionSerializer(
                submission, context=self.get_serializer_context()
            ).data
        )

# =====================================================
# QUIZ VIEWSET
# =====================================================

class QuizViewSet(viewsets.ModelViewSet):
    serializer_class = QuizSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsContentOwnerOrReadOnly()]

        if self.action in ('start', 'submit'):
            return [IsStudentOrReadOnly()]

        return [
            IsTrainerOrAdmin(),
            IsContentOwnerOrReadOnly(),
        ]

    def get_queryset(self):
        user = self.request.user

        quizzes = Quiz.objects.select_related(
            'course',
            'course__trainer',
            'module',
        )

        # Admin can access all quizzes.
        if is_admin(user):
            pass

        # Trainers can access quizzes in their own courses.
        elif user.role == 'trainer':
            quizzes = quizzes.filter(course__trainer=user)

        # Students can access published quizzes
        # only in published courses they are enrolled in.
        elif user.role == 'student':
            quizzes = quizzes.filter(
                is_published=True,
                course__is_published=True,
                course__enrollments__student=user,
            )

        else:
            return quizzes.none()

        # Optional course filtering: ?course=1
        course = self.request.query_params.get('course')

        if course and course.isdigit():
            quizzes = quizzes.filter(course_id=course)

        return quizzes.distinct()


    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        quiz = self.get_object()

        if request.user.role != 'student':
            raise PermissionDenied(
                'Only students can start a quiz.'
            )

        if not quiz.questions.exists():
            raise ValidationError(
                {'detail': 'This quiz has no questions yet.'}
            )

        with transaction.atomic():

            # Lock the quiz to prevent simultaneous starts.
            Quiz.objects.select_for_update().get(pk=quiz.pk)

            attempts = list(
                QuizAttempt.objects.select_for_update().filter(
                    quiz=quiz,
                    student=request.user
                )
            )

            active_attempt = next(
                (
                    attempt for attempt in attempts
                    if attempt.status == 'in_progress'
                ),
                None
            )


            # Expire the active attempt when its deadline passes.
            if active_attempt and quiz.duration_minutes > 0:

                deadline = active_attempt.started_at + timedelta(
                    minutes=quiz.duration_minutes,
                    seconds=30
                )

                if timezone.now() >= deadline:

                    total_marks = sum(
                        question.marks
                        for question in Question.objects.filter(
                            quiz=quiz
                        )
                    )

                    active_attempt.status = 'expired'
                    active_attempt.result = 'fail'
                    active_attempt.submitted_at = timezone.now()
                    active_attempt.total_marks = total_marks

                    active_attempt.save(update_fields=[
                        'status',
                        'result',
                        'submitted_at',
                        'total_marks',
                    ])

                    active_attempt = None

            # Count all completed and expired attempts.
            completed_attempts = sum(
                1 for attempt in attempts
                if attempt.status in (
                    'submitted', 'evaluated', 'expired'
                )
            )

            # Prevent another attempt after the allowed limit.
            if completed_attempts >= quiz.max_attempts:
                return Response(
                    {
                        'detail': 'You have reached the maximum number of attempts.'
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Resume an existing valid attempt.
            if active_attempt:
                return Response(
                    QuizAttemptSerializer(active_attempt).data,
                    status=status.HTTP_200_OK
                )


            attempt = QuizAttempt.objects.create(
                quiz=quiz,
                student=request.user,
                attempt_number=len(attempts) + 1
            )

        return Response(
            QuizAttemptSerializer(attempt).data,
            status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        quiz = self.get_object()

        if request.user.role != 'student':
            raise PermissionDenied(
                'Only students can submit a quiz.'
            )

        # Validate request data.
        serializer = QuizSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        attempt_id = serializer.validated_data['attempt_id']
        answers = serializer.validated_data['answers']

        with transaction.atomic():

            # Lock the attempt to prevent duplicate submissions.
            try:
                attempt = QuizAttempt.objects.select_for_update().get(
                    id=attempt_id,
                    quiz=quiz,
                    student=request.user
                )
            except QuizAttempt.DoesNotExist:
                raise ValidationError({
                    'detail': 'Quiz attempt not found.'
                })

            if attempt.status != 'in_progress':
                raise ValidationError({
                    'detail': 'This attempt has already been submitted or expired.'
                })

            # Check the time limit.
            if quiz.duration_minutes > 0:
                deadline = attempt.started_at + timedelta(
                    minutes=quiz.duration_minutes,
                    seconds=30
                )

                if timezone.now() >= deadline:

                    total_marks = sum(
                        q.marks for q in Question.objects.filter(quiz=quiz)
                    )

                    attempt.status = 'expired'
                    attempt.result = 'fail'
                    attempt.submitted_at = timezone.now()
                    attempt.total_marks = total_marks

                    attempt.save(update_fields=[
                        'status',
                        'result',
                        'submitted_at',
                        'total_marks',
                    ])

                    return Response(
                        {
                            'detail': 'Quiz time has expired. This attempt was closed.'
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

            # Retrieve questions belonging to this quiz.
            questions = list(
                Question.objects.filter(quiz=quiz)
            )

            question_map = {
                question.id: question
                for question in questions
            }

            # Validate question IDs.
            try:
                submitted_ids = [
                    int(question_id)
                    for question_id in answers.keys()
                ]
            except (TypeError, ValueError):
                raise ValidationError({
                    'answers': 'Question IDs must be valid integers.'
                })

            if len(submitted_ids) != len(set(submitted_ids)):
                raise ValidationError({
                    'answers': 'Duplicate question IDs are not allowed.'
                })

            invalid_ids = set(submitted_ids) - set(question_map.keys())

            if invalid_ids:
                raise ValidationError({
                    'answers': 'One or more questions do not belong to this quiz.'
                })

            # Calculate total marks.
            total_marks = sum(
                question.marks for question in questions
            )

            score = 0
            answer_objects = []

            # Evaluate submitted answers.
            for question_id, selected_option in answers.items():

                question = question_map[int(question_id)]

                is_correct = (
                    selected_option == question.correct_option
                )

                marks_obtained = (
                    question.marks if is_correct else 0
                )

                score += marks_obtained

                answer_objects.append(
                    QuizAnswer(
                        attempt=attempt,
                        question=question,
                        selected_option=selected_option,
                        is_correct=is_correct,
                        marks_obtained=marks_obtained
                    )
                )

            # Calculate percentage.
            percentage = Decimal('0.00')

            if total_marks > 0:
                percentage = (
                    Decimal(score) * Decimal('100')
                    / Decimal(total_marks)
                ).quantize(Decimal('0.01'))

            # Determine pass or fail.
            result = (
                'pass'
                if percentage >= quiz.pass_percentage
                else 'fail'
            )

            # Save student answers.
            QuizAnswer.objects.bulk_create(answer_objects)

            # Update the attempt.
            attempt.score = score
            attempt.total_marks = total_marks
            attempt.percentage = percentage
            attempt.result = result
            attempt.status = 'evaluated'
            attempt.submitted_at = timezone.now()

            attempt.save(update_fields=[
                'score',
                'total_marks',
                'percentage',
                'result',
                'status',
                'submitted_at',
            ])

        return Response(
            QuizAttemptSerializer(attempt).data,
            status=status.HTTP_200_OK
        )


# =====================================================
# QUESTION VIEWSET
# =====================================================

class QuestionViewSet(viewsets.ModelViewSet):
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_serializer_class(self):
        if self.request.user.role == 'student':
            return StudentQuestionSerializer

        return TrainerQuestionSerializer

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsContentOwnerOrReadOnly()]

        return [
            IsTrainerOrAdmin(),
            IsContentOwnerOrReadOnly(),
        ]

    def get_queryset(self):
        user = self.request.user

        questions = Question.objects.select_related(
            'quiz',
            'quiz__course',
            'quiz__course__trainer',
            'quiz__module',
        )

        # Admin can access all questions.
        if is_admin(user):
            pass

        # Trainers can access questions in their own courses.
        elif user.role == 'trainer':
            questions = questions.filter(
                quiz__course__trainer=user
            )

        # Students can access questions in published quizzes
        # of published courses they are enrolled in.
        elif user.role == 'student':
            questions = questions.filter(
                quiz__is_published=True,
                quiz__course__is_published=True,
                quiz__course__enrollments__student=user,
            )

        else:
            return questions.none()

        # Optional filtering: ?quiz=1
        quiz = self.request.query_params.get('quiz')

        if quiz and quiz.isdigit():
            questions = questions.filter(quiz_id=quiz)

        return questions.distinct()

class QuizAttemptViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Students see their own attempts.
    Trainers see attempts on quizzes in their own courses.
    Admins see all attempts.
    Attempts are created through QuizViewSet actions.
    """

    serializer_class = QuizAttemptSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        attempts = QuizAttempt.objects.select_related(
            'quiz', 'quiz__course', 'student'
        )

        if is_admin(user):
            pass
        elif user.role == 'trainer':
            attempts = attempts.filter(
                quiz__course__trainer=user
            )
        elif user.role == 'student':
            attempts = attempts.filter(student=user)
        else:
            return attempts.none()

        quiz = self.request.query_params.get('quiz')

        if quiz and quiz.isdigit():
            attempts = attempts.filter(quiz_id=quiz)

        return attempts

class CourseReviewViewSet(viewsets.ModelViewSet):
    serializer_class = CourseReviewSerializer
    permission_classes = [IsStudentForReviewWrite]

    def get_queryset(self):
        user = self.request.user

        reviews = CourseReview.objects.select_related(
            'student', 'course'
        )

        if is_admin(user):
            pass

        elif user.role == 'trainer':
            reviews = reviews.filter(course__trainer=user)

        elif user.role == 'student':
            reviews = reviews.filter(
                course__enrollments__student=user
            )

        else:
            return reviews.none()

        course = self.request.query_params.get('course')

        if course and course.isdigit():
            reviews = reviews.filter(course_id=course)

        return reviews.distinct()

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()

        except IntegrityError:
            raise ValidationError({
                'course': [
                    'You have already reviewed this course.'
                ]
            })





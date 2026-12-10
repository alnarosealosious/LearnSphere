from django.utils import timezone
from rest_framework import serializers
from .models import (Course, Module, Lesson, Material, Enrollment, LessonProgress, Assignment, AssignmentSubmission,
                     Quiz, Question, QuizAttempt, CourseReview)
from .permissions import is_admin

def check_owner(request, course):
    """
    Only the course owner or an admin can add
    or associate content with a course.
    """
    user = request.user

    if not is_admin(user) and course.trainer_id != user.id:
        raise serializers.ValidationError(
            "You can only add content to your own courses."
        )

class MaterialSerializer(serializers.ModelSerializer):

    class Meta:
        model = Material
        fields = [
            'id',
            'lesson',
            'title',
            'file',
            'uploaded_at',
        ]
        read_only_fields = ['id', 'uploaded_at']

    def validate_lesson(self, value):
        check_owner(
            self.context['request'],
            value.module.course
        )
        return value


class LessonSerializer(serializers.ModelSerializer):

    materials = MaterialSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = Lesson
        fields = [
            'id',
            'module',
            'title',
            'description',
            'video',
            'video_url',
            'order',
            'duration_minutes',
            'created_at',
            'materials',
        ]
        read_only_fields = ['id', 'created_at']

    def validate_module(self, value):
        check_owner(
            self.context['request'],
            value.course
        )
        return value


class ModuleSerializer(serializers.ModelSerializer):

    lessons = LessonSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = Module
        fields = [
            'id',
            'course',
            'title',
            'description',
            'order',
            'created_at',
            'lessons',
        ]
        read_only_fields = ['id', 'created_at']

    def validate_course(self, value):
        check_owner(
            self.context['request'],
            value
        )
        return value

class CourseSerializer(serializers.ModelSerializer):

    trainer_name = serializers.CharField(
        source='trainer.username',
        read_only=True
    )

    modules = serializers.SerializerMethodField()
    is_enrolled = serializers.SerializerMethodField()
    average_rating = serializers.FloatField(read_only=True)
    review_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Course
        fields = [
            'id',
            'title',
            'description',
            'category',
            'thumbnail',
            'trainer',
            'trainer_name',
            'price',
            'is_published',
            'created_at',
            'updated_at',
            'modules',
            'is_enrolled',
            'average_rating',
            'review_count',
        ]

        read_only_fields = [
            'id',
            'trainer',
            'created_at',
            'updated_at',
        ]

    def _can_see_content(self, obj):

        user = self.context['request'].user

        # Admin can see all content.
        if is_admin(user):
            return True

        # Trainers can see published courses
        # and their own courses.
        if user.role == 'trainer':
            return obj.is_published or obj.trainer_id == user.id

        # Students must be enrolled.
        return Enrollment.objects.filter(
            student=user,
            course=obj
        ).exists()

    def get_modules(self, obj):

        if not self._can_see_content(obj):
            return []

        return ModuleSerializer(
            obj.modules.all(),
            many=True,
            context=self.context
        ).data

    def get_is_enrolled(self, obj):

        user = self.context['request'].user

        if not user.is_authenticated or user.role != 'student':
            return False

        return Enrollment.objects.filter(
            student=user,
            course=obj
        ).exists()

    def validate_price(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Price cannot be negative."
            )
        return value

class EnrollmentSerializer(serializers.ModelSerializer):

    course_title = serializers.CharField(
        source='course.title',
        read_only=True
    )

    trainer_name = serializers.CharField(
        source='course.trainer.username',
        read_only=True
    )

    class Meta:
        model = Enrollment

        fields = [
            'id',
            'student',
            'course',
            'course_title',
            'trainer_name',
            'enrolled_at',
            'progress_percentage',
            'is_completed',
        ]

        read_only_fields = [
            'id',
            'student',
            'enrolled_at',
            'progress_percentage',
            'is_completed',
        ]

    def validate_course(self, value):

        user = self.context['request'].user

        if user.role != 'student':
            raise serializers.ValidationError(
                "Only students can enroll in courses."
            )

        if not value.is_published:
            raise serializers.ValidationError(
                "You can only enroll in published courses."
            )

        if Enrollment.objects.filter(
            student=user,
            course=value
        ).exists():
            raise serializers.ValidationError(
                "You are already enrolled in this course."
            )

        return value

class LessonProgressSerializer(serializers.ModelSerializer):

    lesson_title = serializers.CharField(
        source='lesson.title',
        read_only=True
    )

    class Meta:
        model = LessonProgress

        fields = [
            'id',
            'student',
            'lesson',
            'lesson_title',
            'completed_at'
        ]

        read_only_fields = [
            'id',
            'student',
            'completed_at'
        ]

    def validate_lesson(self, value):
        user = self.context['request'].user
        course = value.module.course

        if user.role != 'student':
            raise serializers.ValidationError(
                'Only students can complete lessons.'
            )

        if not Enrollment.objects.filter(
            student=user,
            course=course
        ).exists():
            raise serializers.ValidationError(
                'You must enroll in this course first.'
            )

        if LessonProgress.objects.filter(
            student=user,
            lesson=value
        ).exists():
            raise serializers.ValidationError(
                'You have already completed this lesson.'
            )

        return value


class AssignmentSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(
        source='course.title',
        read_only=True
    )

    module_title = serializers.CharField(
        source='module.title',
        read_only=True,
        default=None
    )

    trainer_name = serializers.CharField(
        source='course.trainer.username',
        read_only=True
    )

    class Meta:
        model = Assignment
        fields = [
            'id',
            'course',
            'course_title',
            'module',
            'module_title',
            'trainer_name',
            'title',
            'description',
            'attachment',
            'due_date',
            'max_marks',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'created_at',
        ]

    def validate_course(self, value):
        check_owner(self.context['request'], value)
        return value

    def validate(self, data):
        course = data.get(
            'course',
            self.instance.course if self.instance else None
        )

        module = data.get(
            'module',
            self.instance.module if self.instance else None
        )

        # Verify course ownership during creation and updates.
        if course:
            check_owner(self.context['request'], course)

        # Ensure the module belongs to the selected course.
        if module and course and module.course_id != course.id:
            raise serializers.ValidationError({
                'module': 'This module does not belong to the selected course.'
            })

        return data

    def validate_max_marks(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'Max marks must be greater than 0.'
            )
        return value


class AssignmentSubmissionSerializer(serializers.ModelSerializer):
    """Used by students to submit their assignment work."""

    assignment_title = serializers.CharField(
        source='assignment.title',
        read_only=True
    )

    student_name = serializers.CharField(
        source='student.username',
        read_only=True
    )

    max_marks = serializers.IntegerField(
        source='assignment.max_marks',
        read_only=True
    )

    class Meta:
        model = AssignmentSubmission

        fields = [
            'id',
            'assignment',
            'assignment_title',
            'student',
            'student_name',
            'max_marks',
            'submission_text',
            'attachment',
            'submitted_at',
            'status',
            'marks_obtained',
            'feedback',
            'graded_at',
        ]

        read_only_fields = [
            'id',
            'student',
            'submitted_at',
            'status',
            'marks_obtained',
            'feedback',
            'graded_at',
        ]

    def validate_assignment(self, value):

        # Prevent changing the assignment after submission.
        if self.instance is not None:
            raise serializers.ValidationError(
                'You cannot change the assignment after submitting.'
            )

        user = self.context['request'].user

        # Only students can submit assignments.
        if user.role != 'student':
            raise serializers.ValidationError(
                'Only students can submit assignments.'
            )

        # Check whether the student is enrolled in the course.
        if not Enrollment.objects.filter(
            student=user,
            course=value.course
        ).exists():
            raise serializers.ValidationError(
                'You must enroll in this course first.'
            )

        # Check assignment deadline.
        if (
            value.due_date and
            value.due_date < timezone.now()
        ):
            raise serializers.ValidationError(
                'The assignment submission deadline has passed.'
            )

        # Prevent duplicate submissions.
        if AssignmentSubmission.objects.filter(
            student=user,
            assignment=value
        ).exists():
            raise serializers.ValidationError(
                'You have already submitted this assignment.'
            )

        return value

    def validate(self, data):

        # Require either answer text or an uploaded file.
        submission_text = data.get('submission_text', '').strip()
        attachment = data.get('attachment')

        if not submission_text and not attachment:
            raise serializers.ValidationError(
                'Please provide answer text or upload a file.'
            )

        return data

    def create(self, validated_data):

        # Automatically associate the submission with the logged-in student.
        validated_data['student'] = self.context['request'].user

        return super().create(validated_data)

class GradeSubmissionSerializer(serializers.ModelSerializer):
    """Used by trainers to grade student submissions."""

    class Meta:
        model = AssignmentSubmission
        fields = [
            'marks_obtained',
            'feedback',
        ]
        extra_kwargs = {
            'marks_obtained': {'required': True, 'allow_null': False},
        }

    def validate_marks_obtained(self, value):
        if value is None:
            raise serializers.ValidationError(
                'Marks are required.'
            )

        if value > self.instance.assignment.max_marks:
            raise serializers.ValidationError(
                f'Marks cannot exceed '
                f'{self.instance.assignment.max_marks}.'
            )

        return value

    def update(self, instance, validated_data):
        instance.marks_obtained = validated_data['marks_obtained']
        instance.feedback = validated_data.get('feedback', '')
        instance.status = 'graded'
        instance.graded_at = timezone.now()

        instance.save()

        return instance

class QuizSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(
        source='course.title',
        read_only=True
    )

    module_title = serializers.CharField(
        source='module.title',
        read_only=True,
        default=None
    )

    trainer_name = serializers.CharField(
        source='course.trainer.username',
        read_only=True
    )

    question_count = serializers.IntegerField(
        source='questions.count',
        read_only=True
    )

    class Meta:
        model = Quiz
        fields = [
            'id',
            'course',
            'course_title',
            'module',
            'module_title',
            'trainer_name',
            'title',
            'instructions',
            'duration_minutes',
            'pass_percentage',
            'max_attempts',
            'is_published',
            'question_count',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'created_at',
        ]

    def validate_course(self, value):
        check_owner(self.context['request'], value)
        return value

    def validate_duration_minutes(self, value):
        if value < 1:
            raise serializers.ValidationError(
                'Quiz duration must be at least 1 minute.'
            )
        return value

    def validate_pass_percentage(self, value):
        if value > 100:
            raise serializers.ValidationError(
                'Pass percentage cannot exceed 100.'
            )
        return value

    def validate_max_attempts(self, value):
        if value < 1:
            raise serializers.ValidationError(
                'At least 1 attempt is required.'
            )
        return value

    def validate(self, data):
        course = data.get(
            'course',
            self.instance.course if self.instance else None
        )

        module = data.get(
            'module',
            self.instance.module if self.instance else None
        )

        # Validate course ownership during both create and update.
        if course:
            check_owner(self.context['request'], course)

        # Ensure the selected module belongs to the selected course.
        if module and course and module.course_id != course.id:
            raise serializers.ValidationError({
                'module': (
                    'This module does not belong to the selected course.'
                )
            })

        return data

class TrainerQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = [
            'id',
            'quiz',
            'text',
            'option_a',
            'option_b',
            'option_c',
            'option_d',
            'correct_option',
            'marks',
            'order',
        ]
        read_only_fields = ['id']

    def validate_quiz(self, value):
        user = self.context['request'].user

        if not is_admin(user) and value.course.trainer_id != user.id:
            raise serializers.ValidationError(
                'You can only manage questions for your own courses.'
            )

        return value

    def validate_marks(self, value):
        if value < 1:
            raise serializers.ValidationError(
                'Question marks must be at least 1.'
            )
        return value

class StudentQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = [
            'id',
            'text',
            'option_a',
            'option_b',
            'option_c',
            'option_d',
            'marks',
            'order',
        ]
        read_only_fields = fields

class QuizAttemptSerializer(serializers.ModelSerializer):

    quiz_title = serializers.CharField(
        source='quiz.title',
        read_only=True
    )

    student_name = serializers.CharField(
        source='student.username',
        read_only=True
    )

    class Meta:
        model = QuizAttempt

        fields = [
            'id',
            'quiz',
            'quiz_title',
            'student',
            'student_name',
            'attempt_number',
            'started_at',
            'submitted_at',
            'score',
            'total_marks',
            'percentage',
            'result',
            'status',
        ]

        read_only_fields = fields

class QuizSubmitSerializer(serializers.Serializer):
    attempt_id = serializers.IntegerField()

    answers = serializers.DictField(
        child=serializers.ChoiceField(
            choices=['A', 'B', 'C', 'D']
        )
    )

class CourseReviewSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(
        source='student.username',
        read_only=True
    )

    course_title = serializers.CharField(
        source='course.title',
        read_only=True
    )

    class Meta:
        model = CourseReview
        fields = [
            'id', 'student', 'student_name',
            'course', 'course_title',
            'rating', 'comment',
            'created_at', 'updated_at',
        ]

        read_only_fields = [
            'id', 'student', 'student_name',
            'course_title', 'created_at', 'updated_at',
        ]

    def validate_rating(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError(
                'Rating must be between 1 and 5.'
            )
        return value

    def validate_course(self, value):
        if self.instance is not None:
            if value != self.instance.course:
                raise serializers.ValidationError(
                    'The course of a review cannot be changed.'
                )
            return value

        user = self.context['request'].user

        if user.role != 'student':
            raise serializers.ValidationError(
                'Only students can write reviews.'
            )

        if not Enrollment.objects.filter(
            student=user, course=value
        ).exists():
            raise serializers.ValidationError(
                'You must be enrolled in this course to review it.'
            )

        if CourseReview.objects.filter(
            student=user, course=value
        ).exists():
            raise serializers.ValidationError(
                'You have already reviewed this course.'
            )

        return value

    def create(self, validated_data):
        validated_data['student'] = self.context['request'].user
        return super().create(validated_data)







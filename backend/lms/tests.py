

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Course, Enrollment, Lesson, LessonProgress, Module

User = get_user_model()

URL = '/api/courses/progress/'


class LessonProgressAPITests(APITestCase):

    def setUp(self):
        # Create trainer
        self.trainer = User.objects.create_user(
            username='trainer_t',
            password='Pass@12345',
            role='trainer'
        )

        # Create students
        self.student = User.objects.create_user(
            username='student_t',
            password='Pass@12345',
            role='student'
        )

        self.other_student = User.objects.create_user(
            username='student_other',
            password='Pass@12345',
            role='student'
        )

        # Create admin
        self.admin = User.objects.create_superuser(
            username='admin_t',
            password='Pass@12345',
            email='admin@example.com'
        )

        # Create course
        self.course = Course.objects.create(
            title='Test Course',
            description='Test course description',
            category='Programming',
            trainer=self.trainer,
            is_published=True,
        )

        # Create module
        module = Module.objects.create(
            course=self.course,
            title='Module 1'
        )

        # Create lessons
        self.lesson1 = Lesson.objects.create(
            module=module,
            title='Lesson 1',
            video_url='https://example.com/1',
            order=1
        )

        self.lesson2 = Lesson.objects.create(
            module=module,
            title='Lesson 2',
            video_url='https://example.com/2',
            order=2
        )

        # Enroll the first student
        self.enrollment = Enrollment.objects.create(
            student=self.student,
            course=self.course
        )

    # Test 1: Unauthenticated user cannot access API
    def test_no_token_returns_401(self):
        response = self.client.post(
            URL,
            {'lesson': self.lesson1.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # Test 2: Enrolled student can complete a lesson
    def test_enrolled_student_can_complete_lesson(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.post(
            URL,
            {'lesson': self.lesson1.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(response.data['course_progress'], 50)

        self.assertTrue(
            LessonProgress.objects.filter(
                student=self.student,
                lesson=self.lesson1
            ).exists()
        )

    # Test 3: Completing all lessons marks course as completed
    def test_progress_reaches_100_and_marks_completed(self):
        self.client.force_authenticate(user=self.student)

        self.client.post(URL, {'lesson': self.lesson1.id})

        response = self.client.post(
            URL,
            {'lesson': self.lesson2.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(response.data['course_progress'], 100)

        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.enrollment.progress_percentage,
            100
        )

        self.assertTrue(self.enrollment.is_completed)

    # Test 4: Duplicate lesson completion is rejected
    def test_duplicate_completion_returns_400(self):
        self.client.force_authenticate(user=self.student)

        self.client.post(URL, {'lesson': self.lesson1.id})

        response = self.client.post(
            URL,
            {'lesson': self.lesson1.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            LessonProgress.objects.filter(
                student=self.student
            ).count(),
            1
        )

    # Test 5: Student without enrollment cannot complete a lesson
    def test_not_enrolled_student_returns_400(self):
        self.client.force_authenticate(user=self.other_student)

        response = self.client.post(
            URL,
            {'lesson': self.lesson1.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(LessonProgress.objects.count(), 0)

    # Test 6: Trainer cannot complete lessons
    def test_trainer_cannot_complete_lesson(self):
        self.client.force_authenticate(user=self.trainer)

        response = self.client.post(
            URL,
            {'lesson': self.lesson1.id}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # Test 7: Student cannot delete progress
    def test_student_cannot_delete_progress(self):
        self.client.force_authenticate(user=self.student)

        created = self.client.post(
            URL,
            {'lesson': self.lesson1.id}
        )

        self.assertEqual(
            created.status_code,
            status.HTTP_201_CREATED
        )

        response = self.client.delete(
            f"{URL}{created.data['id']}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    # Test 8: Student sees only their own progress
    def test_student_sees_only_own_progress(self):
        Enrollment.objects.create(
            student=self.other_student,
            course=self.course
        )

        LessonProgress.objects.create(
            student=self.student,
            lesson=self.lesson1
        )

        LessonProgress.objects.create(
            student=self.other_student,
            lesson=self.lesson2
        )

        self.client.force_authenticate(user=self.student)

        response = self.client.get(URL)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]['lesson'],
            self.lesson1.id
        )

    # Test 9: Trainer sees progress in their own course
    def test_trainer_sees_progress_in_own_course(self):
        LessonProgress.objects.create(
            student=self.student,
            lesson=self.lesson1
        )

        self.client.force_authenticate(user=self.trainer)

        response = self.client.get(URL)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 1)

    # Test 10: Admin can see all progress records
    def test_admin_sees_all_progress(self):
        Enrollment.objects.create(
            student=self.other_student,
            course=self.course
        )

        LessonProgress.objects.create(
            student=self.student,
            lesson=self.lesson1
        )

        LessonProgress.objects.create(
            student=self.other_student,
            lesson=self.lesson2
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(URL)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 2)



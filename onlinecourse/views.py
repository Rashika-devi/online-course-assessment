
from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.views import generic
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
import logging

from .models import Course, Enrollment, Choice, Submission

logger = logging.getLogger(__name__)


def registration_request(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('psw')
        first_name = request.POST.get('firstname')
        last_name = request.POST.get('lastname')

        if User.objects.filter(username=username).exists():
            return render(request, 'onlinecourse/user_registration_bootstrap.html', {
                'message': 'Username already exists'
            })

        user = User.objects.create_user(
            username=username,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        login(request, user)
        return HttpResponseRedirect(reverse('onlinecourse:index'))

    return render(request, 'onlinecourse/user_registration_bootstrap.html')


def login_request(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('psw')
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return HttpResponseRedirect(reverse('onlinecourse:index'))

        return render(request, 'onlinecourse/user_login_bootstrap.html', {
            'message': 'Invalid username or password'
        })

    return render(request, 'onlinecourse/user_login_bootstrap.html')


def logout_request(request):
    logout(request)
    return HttpResponseRedirect(reverse('onlinecourse:index'))


def check_if_enrolled(user, course):
    if not user.is_authenticated:
        return False

    return Enrollment.objects.filter(
        user=user,
        course=course
    ).exists()


class CourseListView(generic.ListView):
    template_name = 'onlinecourse/course_list_bootstrap.html'
    context_object_name = 'course_list'

    def get_queryset(self):
        return Course.objects.order_by('-pub_date')


class CourseDetailView(generic.DetailView):
    model = Course
    template_name = 'onlinecourse/course_detail_bootstrap.html'
    context_object_name = 'course'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        course = self.get_object()
        context['is_enrolled'] = check_if_enrolled(
            self.request.user,
            course
        )
        return context


@login_required
def enroll(request, course_id):
    course = get_object_or_404(Course, pk=course_id)

    Enrollment.objects.get_or_create(
        user=request.user,
        course=course
    )

    return HttpResponseRedirect(
        reverse('onlinecourse:course_details', args=(course.id,))
    )


def extract_answers(request):
    submitted_answers = []

    for key in request.POST:
        if key.startswith('choice'):
            value = request.POST[key]

            try:
                choice_id = int(value)
                submitted_answers.append(choice_id)
            except (TypeError, ValueError):
                continue

    return submitted_answers


@login_required
def submit(request, course_id):
    if request.method != 'POST':
        return redirect('onlinecourse:course_details', pk=course_id)

    course = get_object_or_404(Course, pk=course_id)

    enrollment = get_object_or_404(
        Enrollment,
        user=request.user,
        course=course
    )

    submission = Submission.objects.create(
        enrollment=enrollment
    )

    selected_answers = extract_answers(request)

    choices = Choice.objects.filter(
        id__in=selected_answers,
        question__course=course
    )

    submission.choices.set(choices)

    return redirect(
        'onlinecourse:show_exam_result',
        course_id=course.id,
        submission_id=submission.id
    )


@login_required
def show_exam_result(request, course_id, submission_id):
    course = get_object_or_404(Course, pk=course_id)

    submission = get_object_or_404(
        Submission,
        pk=submission_id,
        enrollment__user=request.user,
        enrollment__course=course
    )

    questions = course.question_set.all()
    selected_choices = submission.choices.all()

    total_score = 0
    maximum_score = sum(question.grade for question in questions)
    question_results = []

    for question in questions:
        correct_choices = question.choice_set.filter(
            is_correct=True
        )

        selected = selected_choices.filter(
            question=question
        )

        correct_ids = set(
            correct_choices.values_list('id', flat=True)
        )

        selected_ids = set(
            selected.values_list('id', flat=True)
        )

        is_correct = (
            correct_ids == selected_ids and len(correct_ids) > 0
        )

        if is_correct:
            total_score += question.grade

        question_results.append({
            'question': question,
            'selected_choices': selected,
            'correct_choices': correct_choices,
            'is_correct': is_correct
        })

    grade = (
        round(total_score / maximum_score * 100)
        if maximum_score > 0 else 0
    )

    context = {
        'course': course,
        'submission': submission,
        'grade': grade,
        'score': total_score,
        'maximum_score': maximum_score,
        'question_results': question_results
    }

    return render(
        request,
        'onlinecourse/exam_result_bootstrap.html',
        context
    )


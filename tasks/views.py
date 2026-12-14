from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from .forms import CommentForm, SignUpForm, TaskForm
from .models import Comment, Task

class SignUpView(CreateView):
    form_class = SignUpForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("task-list")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        return response

class TaskListView(LoginRequiredMixin, ListView):
    model = Task
    template_name = "tasks/task_list.html"
    context_object_name = "tasks"

    def get_queryset(self):
        qs = Task.objects.select_related("owner")
        if not self.request.user.is_staff:
            qs = qs.filter(owner=self.request.user)
        status = self.request.GET.get("status")
        priority = self.request.GET.get("priority")
        due = self.request.GET.get("due")
        if status:
            qs = qs.filter(status=status)
        if priority:
            qs = qs.filter(priority=priority)
        if due == "overdue":
            from django.utils import timezone
            qs = qs.filter(due_date__lt=timezone.localdate()).exclude(status=Task.Status.DONE)
        elif due == "upcoming":
            from django.utils import timezone
            qs = qs.filter(due_date__gte=timezone.localdate())
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status_choices"] = Task.Status.choices
        context["priority_choices"] = Task.Priority.choices
        return context

class TaskCreateView(LoginRequiredMixin, CreateView):
    model = Task
    form_class = TaskForm
    template_name = "tasks/task_form.html"

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)

class TaskDetailView(LoginRequiredMixin, DetailView):
    model = Task
    template_name = "tasks/task_detail.html"
    context_object_name = "task"

    def get_queryset(self):
        qs = Task.objects.select_related("owner")
        return qs if self.request.user.is_staff else qs.filter(owner=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["comment_form"] = CommentForm()
        return context

class OwnerOrStaffMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        task = self.get_object()
        return self.request.user.is_staff or task.owner_id == self.request.user.id

class TaskUpdateView(OwnerOrStaffMixin, UpdateView):
    model = Task
    form_class = TaskForm
    template_name = "tasks/task_form.html"

class TaskDeleteView(OwnerOrStaffMixin, DeleteView):
    model = Task
    template_name = "tasks/task_confirm_delete.html"
    success_url = reverse_lazy("task-list")

class CommentCreateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        task = Task.objects.filter(pk=pk)
        if not request.user.is_staff:
            task = task.filter(owner=request.user)
        task = task.first()
        if task is None:
            from django.http import Http404
            raise Http404
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.task = task
            comment.author = request.user
            comment.save()
        return redirect(task.get_absolute_url())

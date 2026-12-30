from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import Q
from django.utils import timezone
from django.views.generic import TemplateView

from rard.research.models import Fragment
from rard.research.views.list import ListView


class HomeView(TemplateView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            # Use the same expiry boundary as LockableModel.check_lock_expired.
            # Do not remove expired locks or notify requesters on a dashboard GET.
            context["active_locks"] = list(
                self.request.user.objectlock_set.filter(
                    Q(locked_until__isnull=True) | Q(locked_until__gte=timezone.now())
                )
            )
        return context

    def get_template_names(self):
        if not self.request.user.is_authenticated:
            return ["pages/front.html"]
        else:
            return ["research/home.html"]


class AnonymousListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    paginate_by = 10
    model = Fragment
    permission_required = ("research.view_fragment",)
    template_name = "research/anonymous_list.html"

    def get_queryset(self):
        from django.db.models import F

        return (
            super()
            .get_queryset()
            .filter(is_anonymous=True)
            .annotate(topic=F("topics__name"))
            .order_by("topic", "topiclink__order")
        )

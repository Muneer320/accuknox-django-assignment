from django.http import JsonResponse
from django.urls import path


def index(request):
    return JsonResponse(
        {
            "project": "AccuKnox Django assignment",
            "run_demonstrations": "python manage.py demonstrate",
            "run_tests": "python manage.py test",
        }
    )


urlpatterns = [path("", index)]

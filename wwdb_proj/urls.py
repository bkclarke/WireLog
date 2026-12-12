#wwdb_proj URL Configuration

from django.contrib import admin
from django.urls import include, path
from django.contrib.auth.decorators import login_not_required
from django.views.generic import RedirectView
from django.conf import settings
from django.urls import re_path
from django.views.static import serve


def media(request, path):
    """An uploaded file, from MEDIA_ROOT as it is now."""
    return serve(request, path, document_root=settings.MEDIA_ROOT)


urlpatterns = [
    # Public, like the home page it points to.
    path('', login_not_required(RedirectView.as_view(pattern_name='home', permanent=False))),
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    path('accounts/', include('accounts.urls')),
    path('wwdb/', include('wwdb.urls')),
    # Uploaded files, e.g. break test reports. Signed-in users only
    # (LoginRequiredMiddleware); gunicorn and whitenoise don't serve them.
    re_path(r'^media/(?P<path>.*)$', media),
]

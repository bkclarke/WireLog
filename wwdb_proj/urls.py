#wwdb_proj URL Configuration

from django.contrib import admin
from django.urls import include, path
from django.contrib.auth.decorators import login_not_required
from django.views.generic import RedirectView

urlpatterns = [
    # Public, like the home page it points to.
    path('', login_not_required(RedirectView.as_view(pattern_name='home', permanent=False))),
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    path('accounts/', include('accounts.urls')),
    path('wwdb/', include('wwdb.urls')),
]

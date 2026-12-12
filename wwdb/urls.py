# wwdb/urls.py
from django.urls import path, re_path
from django.views.generic import RedirectView
from . import views
from .views import *


urlpatterns = [
    path('home/', views.home, name='home'),
    path('accounts/logout/', views.custom_logout, name='logout'),

    #URLS related to cast reporting
    path('casts/<int:pk>/', views.castdetail, name='castdetail'),
    path('casts/<id>/castenddetail/', views.castenddetail, name='castenddetail'),
    path('casts/', views.caststart, name='caststart'),
    path('casts/manualenter/', views.castmanualenter, name='castmanualenter'),
    path('casts/caststartend/', views.caststartend, name='caststartend'),
    path('casts/<int:id>/manualedit/', views.castmanualedit, name='castmanualedit'),
    path('casts/<int:id>/edit/', views.castedit, name='castedit'),
    path('casts/<int:pk>/delete/', CastDelete.as_view(), name='castdelete'),
    path('casts/<id>/castend/', views.castend, name='castend'),
    path('casts/cast_end/', views.cast_end, name='cast_end'),


    #URLS related to configuration
    path('configuration/cruiseadd/', views.cruiseadd, name='cruiseadd'),
    path('configuration/<int:pk>/delete/', CruiseDelete.as_view(), name='cruisedelete'),
    path('configuration/cruise/<int:id>/edit/', views.cruiseedit, name='cruiseedit'),
    path('configuration/cruises/', views.cruiseconfigurehome, name='cruiseconfigurehome'),
    # The old single Configuration page; its tabs are now separate pages.
    path('configuration/cruiseconfiguration/', RedirectView.as_view(pattern_name='cruiseconfigurehome')),
    path('configuration/operators/', views.operatorlist, name='operatorlist'),
    path('configuration/terminationtypes/', views.terminationtypelist, name='terminationtypelist'),
    path('configuration/terminationtypes/add/', views.terminationtypeadd, name='terminationtypeadd'),
    path('configuration/terminationtypes/<int:pk>/edit/', views.terminationtypeedit, name='terminationtypeedit'),
    path('configuration/terminationtypes/<int:pk>/delete/', views.terminationtypedelete, name='terminationtypedelete'),
    path('configuration/deployments/', views.deploymentlist, name='deploymentlist'),
    path('configuration/vessel/', views.sitesettings, name='sitesettings'),
    path('configuration/winches/', views.winchlist, name='winchlist'),
    path('configuration/winches/<int:pk>/', views.winchdetail, name='winchdetail'),
    # A wire's factor of safety is edited with the wire (Equipment > Tension members).
    path('configuration/factorsofsafety/', RedirectView.as_view(pattern_name='wirelist')),
    path('configuration/operatorlist/', RedirectView.as_view(pattern_name='operatorlist')),
    path('configuration/operator/<int:pk>/operatordetail/', OperatorDetail.as_view(), name='operatordetail'),
    path('configuration/operator/<int:pk>/edit/', OperatorEdit.as_view(), name='operatoredit'),
    path('configuration/operator/<int:id>/editstatus/', views.operatoreditstatus, name='operatoreditstatus'),
    path('configuration/operatoradd/', views.operatoradd, name='operatoradd'),
    path('configuration/operatortableadd/', views.operatortableadd, name='operatortableadd'),
    path('configuration/<int:winchoperator_pk>/operatortabledelete/', views.operatortabledelete, name='operatortabledelete'),
    path('configuration/<int:winchoperator_pk>/operatortableedit/', views.operatortableedit, name='operatortableedit'), 
    path('configuration/deploymentlist/', RedirectView.as_view(pattern_name='deploymentlist')),
    path('configuration/deployment/<int:pk>/deploymentdetail/', DeploymentDetail.as_view(), name='deploymentdetail'),
    path('configuration/deployment/<int:pk>/edit/', DeploymentEdit.as_view(), name='deploymentedit'),
    path('configuration/deployment/<int:id>/editstatus/', views.deploymenteditstatus, name='deploymenteditstatus'),
    path('configuration/deploymentadd/', views.deploymentadd, name='deploymentadd'),
    path('configuration/deploymenttableadd/', views.deploymenttableadd, name='deploymenttableadd'),
    path('configuration/<int:deployment_pk>/deploymenttabledelete/', views.deploymenttabledelete, name='deploymenttabledelete'),
    path('configuration/<int:deployment_pk>/deploymenttableedit/', views.deploymenttableedit, name='deploymenttableedit'), 
    path('configuration/winchtableadd/', views.winchtableadd, name='winchtableadd'),
    path('configuration/<int:winch_pk>/winchtabledelete/', views.winchtabledelete, name='winchtabledelete'),
    path('configuration/<int:winch_pk>/winchtableedit/', views.winchtableedit, name='winchtableedit'), 
    # Streams and logging settings are on each winch's page now.
    path('configuration/logging/', RedirectView.as_view(pattern_name='winchlist')),
    path('configuration/logging/add/', views.udpstream_add, name='udpstream_add'),
    path('configuration/logging/winch/<int:winch_id>/save/', views.winch_logging_edit, name='winch_logging_edit'),
    path('configuration/logging/<int:stream_id>/edit/', views.udpstream_edit, name='udpstream_edit'),
    path('configuration/logging/<int:stream_id>/delete/', views.udpstream_delete, name='udpstream_delete'),

    #URLS related to inventories 
    path('inventories/wire/<int:pk>/wiredetail/', views.wiredetail, name='wiredetail'),
    path('inventories/wire/<int:id>/edit/', views.wireedit, name='wireedit'),
    path('inventories/wire/<int:id>/editfactorofsafety/', views.wireeditfactorofsafety, name='wireeditfactorofsafety'),
    path('inventories/wireadd/', views.wireadd, name='wireadd'),
    path('inventories/<int:id>/wiredelete/', views.wiredelete, name='wiredelete'),
    path('inventories/wirelist/', views.wirelist, name='wirelist'),
    path('inventories/winch/<int:pk>/winchdetail/', RedirectView.as_view(pattern_name='winchdetail')),
    path('inventories/winch/<int:pk>/edit/', RedirectView.as_view(pattern_name='winchdetail')),
    path('inventories/winch/<int:id>/editstatus/', views.wincheditstatus, name='wincheditstatus'),
    path('inventories/winchadd/', views.winchadd, name='winchadd'),
    path('inventories/winchlist/', RedirectView.as_view(pattern_name='winchlist')),
    path('inventories/wireropedatalist/', views.wireropedatalist, name='wireropedatalist'),
    path('inventories/wireropedata/<int:id>/edit/', views.wireropedataedit, name='wireropedataedit'),
    path('inventories/wireropedataadd/', views.wireropedataadd, name='wireropedataadd'),
    path('inventories/<int:id>/wireropedatadelete/', views.wireropedatadelete, name='wireropedatadelete'),
    path('inventories/wirelocationadd/', views.wirelocationadd, name='wirelocationadd'),
    path('inventories/wirelocation/<int:id>/edit/', views.wirelocationedit, name='wirelocationedit'),
    path('inventories/<int:id>/wirelocationdelete/', views.wirelocationdelete, name='wirelocationdelete'),
    path('inventories/wirelocationlist/', views.wirelocationlist, name='wirelocationlist'),
    path('inventories/locationadd/', views.locationadd, name='locationadd'),
    path('inventories/location/<int:id>/edit/', views.locationedit, name='locationedit'),
    path('inventories/<int:id>/locationdelete/', views.locationdelete, name='locationdelete'),
    path('inventories/locationlist/', views.locationlist, name='locationlist'),




    #URLS related to maintenance
    path('maintenance/breaktestlist/', views.breaktestlist, name='breaktestlist'),
    path('maintenance/cutbackreterminationlist/', views.cutbackreterminationlist, name='cutbackreterminationlist'),
    path('maintenance/cutbackretermination/<int:pk>/', CutbackReterminationDetail.as_view(), name='cutbackreterminationdetail'),
    path('maintenance/cutbackretermination/<int:id>/edit/', views.cutbackreterminationedit, name='cutbackreterminationedit'),
    # The cutback detail's old address.
    re_path(r'^maintenance/cutbackretermination/(?P<pk>\d+)/deploymentdetail/?$',
            RedirectView.as_view(pattern_name='cutbackreterminationdetail')),
    path('maintenance/cutbackreterminationadd/', views.cutbackreterminationadd, name='cutbackreterminationadd'),
    path('maintenance/cutbackretermination/<int:pk>/delete/', CutbackreterminationDelete.as_view(), name='cutbackreterminationdelete'),
    path('maintenance/breaktestadd/', views.breaktestadd, name='breaktestadd'),
    path('maintenance/breaktest/<int:id>/edit/', views.breaktestedit, name='breaktestedit'),
    path('maintenance/breaktest/<int:pk>/breaktestdetail/', views.breaktestdetail, name='breaktestdetail'),
    path('maintenance/breaktest/<int:pk>/delete/', BreaktestDelete.as_view(), name='breaktestdelete'),
    path('maintenance/lubricationadd/', views.lubricationadd, name='lubricationadd'),
    path('maintenance/lubrication/<int:id>/edit/', views.lubricationedit, name='lubricationedit'),
    path('maintenance/lubricationlist/', views.lubricationlist, name='lubricationlist'),
    path('maintenance/lubrication/<int:pk>/lubricationdetail/', views.lubricationdetail, name='lubricationdetail'),
    path('maintenance/lubrication/<int:pk>/delete/', LubricationDelete.as_view(), name='lubricationdelete'),
    path('maintenance/calibration/<int:pk>/delete/', CalibrationDelete.as_view(), name='calibrationdelete'),
    path('maintenance/calibration/<int:pk>/calibrationdetail/', views.calibrationdetail, name='calibrationdetail'),
    path('maintenance/calibrationlist/', views.calibrationlist, name='calibrationlist'),
    path('maintenance/calibration/<int:pk>/edit/', views.calibrationedit, name='calibrationedit'),
    path('maintenance/calibration/<int:pk>/editdetails/', views.calibrationeditdetails, name='calibrationeditdetails'),
    path('maintenance/calibrationworksheet/', views.calibrationworksheet, name='calibrationworksheet'),
    path('maintenance/calibrationlogsheet/<int:pk>/', views.calibrationlogsheet, name='calibrationlogsheet'),

    #URLS related to reports
    path('reports/safeworkingtensions/', views.safeworkingtensions, name='safeworkingtensions'),
    path('reports/safeworkingtensions_file/', views.safeworkingtensions_file, name='safeworkingtensions_file'),
    path('reports/<int:pk>/cruisereport/', views.cruisereport, name='cruisereport'),
    # Cruise reports open from the Cruises list.
    path('reports/cruiselist/', RedirectView.as_view(pattern_name='cruiseconfigurehome')),
    path('<int:pk>/cruise_report_file/', views.cruise_report_file, name='cruise_report_file'),
    path('reports/<int:pk>/wirereport/', views.wirereport, name='wirereport'),
    path('reports/castreport/', views.castreport, name='castreport'),
    path('reports/charts/', charts, name='charts'),
    path('reports/servicestatus/', views.servicestatus, name='servicestatus'),
    path('system/logging-status/', views.logging_status, name='logging_status'),
    path('tests/test_plots/', views.test_plots, name='test_plots'),
    path('zoom-data/', views.chart_data_zoom, name='chart_data_zoom'),
]

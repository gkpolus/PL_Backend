from django.urls import path

from mcp_gateway import views

urlpatterns = [
    path('overview/', views.OverviewView.as_view()),
    path('catalog/', views.CatalogView.as_view()),
    path('tools/', views.ToolListView.as_view()),
    path('users/', views.MCPUserSearchView.as_view()),
    path('connections/', views.ConnectionListView.as_view()),
    path('connections/<int:pk>/', views.ConnectionDetailView.as_view()),
    path('connections/<int:pk>/token/', views.ConnectionTokenView.as_view()),
    path('connections/<int:pk>/token/revoke/', views.ConnectionTokenRevokeView.as_view()),
    path('connections/<int:pk>/rules/', views.ConnectionRulesView.as_view()),
    path('connections/<int:pk>/tools/', views.ConnectionToolsView.as_view()),
    path('roles/', views.RoleListView.as_view()),
    path('roles/<int:pk>/', views.RoleDetailView.as_view()),
    path('audit/', views.AuditListView.as_view()),
    path('audit/<int:pk>/', views.AuditDetailView.as_view()),
    path('operations/', views.OperationListView.as_view()),
    path('operations/<int:pk>/cancel/', views.OperationCancelView.as_view()),
]

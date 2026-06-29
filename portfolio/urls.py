from django.urls import path

from portfolio import views

app_name = "portfolio"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("assets/", views.asset_list, name="asset_list"),
    path("assets/new/", views.asset_create, name="asset_create"),
    path("assets/<int:pk>/edit/", views.asset_edit, name="asset_edit"),
    path("assets/<int:pk>/delete/", views.asset_delete, name="asset_delete"),
    path("assets/<int:asset_pk>/transactions/", views.transaction_list, name="transaction_list"),
    path("assets/<int:asset_pk>/transactions/new/", views.transaction_create, name="transaction_create"),
    path("assets/<int:asset_pk>/transactions/<int:pk>/edit/", views.transaction_edit, name="transaction_edit"),
    path("assets/<int:asset_pk>/transactions/<int:pk>/delete/", views.transaction_delete, name="transaction_delete"),
]

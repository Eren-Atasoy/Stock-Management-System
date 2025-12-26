from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('register/', views.register, name='register'),
    path('products/', views.product_list, name='products'),
    path('products/new/', views.product_create, name='product_create'),
    path('products/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('products/<int:pk>/delete/', views.product_delete, name='product_delete'),
    path('orders/', views.order_list, name='orders'),
    path('orders/new/', views.order_create, name='order_create'),
    path('orders/<int:pk>/status/<str:status>/', views.order_update_status, name='order_update_status'),
    path('categories/', views.category_list, name='categories'),
    path('categories/new/', views.category_create, name='category_create'),
]

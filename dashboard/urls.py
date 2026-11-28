from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_home, name='dashboard_home'),
    path('categories/', views.dashboard_home, name='dashboard_categories'),
    
    # 4 Modules Actions
    path('categories/add/', views.category_add, name='dashboard_category_add'),
    path('brands/add/', views.brand_add, name='dashboard_brand_add'),
    path('brands/<int:brand_id>/delete/', views.brand_delete, name='dashboard_brand_delete'),
    path('labels/add/', views.promotional_label_add, name='dashboard_label_add'),
    path('labels/<int:label_id>/delete/', views.promotional_label_delete, name='dashboard_label_delete'),
    path('puffs/add/', views.puff_count_add, name='dashboard_puff_add'),
    path('puffs/<int:puff_id>/delete/', views.puff_count_delete, name='dashboard_puff_delete'),
    path('products/add/', views.product_add, name='dashboard_product_add'),
    
    # Products & Inventory
    path('products/', views.products_list, name='dashboard_products'),
    path('products/edit/<int:product_id>/', views.product_edit, name='dashboard_product_edit'),
    path('products/delete/<int:product_id>/', views.product_delete, name='dashboard_product_delete'),
    path('products/quick-stock/<int:product_id>/', views.quick_stock_adjust, name='dashboard_quick_stock'),
    path('products/toggle-sale/<int:product_id>/', views.toggle_sale, name='dashboard_toggle_sale'),
    
    # Orders
    path('orders/', views.orders_list, name='dashboard_orders'),
    path('orders/<int:order_id>/', views.order_detail, name='dashboard_order_detail'),
    path('orders/<int:order_id>/status/', views.update_order_status, name='dashboard_update_order_status'),
    path('orders/<int:order_id>/note/', views.add_order_note, name='dashboard_add_order_note'),
    
    # Inquiries & Reviews
    path('messages/', views.messages_list, name='dashboard_messages'),
    path('messages/<int:message_id>/toggle/', views.toggle_message_status, name='dashboard_toggle_message'),
    path('reviews/', views.reviews_list, name='dashboard_reviews'),
    path('reviews/<int:review_id>/delete/', views.delete_review, name='dashboard_delete_review'),
]

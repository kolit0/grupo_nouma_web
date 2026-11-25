from django.urls import path
from . import views

urlpatterns = [
    # Panel de administración (requiere autenticación)
    path('', views.listar_empleados, name='inicio'),
    path('lista-de-empleados/', views.listar_empleados, name='listar_empleados'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('registrar-nuevo-empleado/', views.registrar_empleado, name='registrar_empleado'),
    path('actualizar-empleado/<str:id>/', views.actualizar_empleado, name='actualizar_empleado'),
    path('eliminar-empleado/<str:id>/', views.eliminar_empleado, name='eliminar_empleado'),

    # Vista pública del carnet digital (acceso mediante código QR)
    path('detalles-del-empleado/<str:id>/', views.detalles_empleado, name='detalles_empleado'),
    path('detalles-empleado/<str:id>/', views.detalles_empleado, name='detalles_empleado_alias'),
    path('carnet/<str:id>/', views.detalles_empleado, name='carnet_alias'),
    path('credencial/<str:id>/', views.detalles_empleado, name='credencial_alias'),
]

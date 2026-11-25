"""
Vistas de Gestión de Carnets y Credenciales Digitales (Sistema Identiti - Grupo Nouma).
Arquitectura de Seguridad:
- Vista Pública: detalles_empleado (acceso exclusivo mediante escaneo de código QR).
- Vistas Privadas: login, logout, listar_empleados, registrar_empleado, actualizar_empleado, eliminar_empleado.
  Requieren autenticación de administrador (@login_required).
"""
import os
import uuid
import logging
from io import BytesIO

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import Q
from django.http import HttpResponse, JsonResponse, Http404
from django.urls import reverse

from .models import Empleado

logger = logging.getLogger(__name__)


def get_empleado_by_identifier(identificador):
    """
    Busca un empleado de manera inteligente por ID numérico, código de credencial
    (ej. GN-000033, gn-33, 33, gn....33) o cualquier variante registrada en el QR impreso.
    """
    if not identificador:
        raise Http404("Identificador de credencial no proporcionado.")

    import re
    raw = str(identificador).strip()

    # 1. Búsqueda directa por código exacto o case-insensitive
    emp = Empleado.objects.filter(codigo_empleado__iexact=raw).first()
    if emp:
        return emp

    # 2. Si contiene dígitos, extraer el número (ej. 'gn....33' -> 33, 'GN-000033' -> 33, '33' -> 33)
    num_match = re.search(r'(\d+)', raw)
    if num_match:
        num_val = int(num_match.group(1))
        codigo_formateado = f"GN-{num_val:06d}"

        # Buscar por código formateado (ej. GN-000033)
        emp = Empleado.objects.filter(codigo_empleado__iexact=codigo_formateado).first()
        if emp:
            return emp

        # Buscar por código numérico simple (ej. "33")
        emp = Empleado.objects.filter(codigo_empleado__iexact=str(num_val)).first()
        if emp:
            return emp

        # Buscar por ID en la base de datos (compatibilidad hacia atrás)
        emp = Empleado.objects.filter(id=num_val).first()
        if emp:
            return emp

    # 3. Fallback: coincidencia por ID entero si raw es puramente numérico
    if raw.isdigit():
        emp = Empleado.objects.filter(id=int(raw)).first()
        if emp:
            return emp

    raise Http404(f"No se encontró ninguna credencial activa correspondiente a '{raw}'.")


def generate_unique_filename(file):
    """Genera un nombre único con UUID conservando la extensión original."""
    if not file:
        return None
    extension = os.path.splitext(file.name)[1].lower()
    unique_name = f"{uuid.uuid4()}{extension}"
    return SimpleUploadedFile(unique_name, file.read(), content_type=file.content_type)


def build_qr_code_file(target_url: str):
    """Genera automáticamente una imagen QR de alta resolución apuntando a la URL del carnet."""
    try:
        import qrcode
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=3,
        )
        qr.add_data(target_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#07192f", back_color="white")

        buffer = BytesIO()
        img.save(buffer, format="PNG")
        filename = f"qr-{uuid.uuid4().hex[:12]}.png"
        return ContentFile(buffer.getvalue(), name=filename)
    except Exception as e:
        logger.error(f"Error generando código QR automático: {e}")
        return None


# ==============================================================================
# AUTENTICACIÓN ADMINISTRATIVA
# ==============================================================================

def login_view(request):
    """Pantalla de inicio de sesión exclusiva para el administrador de carnets."""
    if request.user.is_authenticated:
        return redirect('listar_empleados')

    error_message = None
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            next_url = request.POST.get('next') or request.GET.get('next') or reverse('listar_empleados')
            return redirect(next_url)
        else:
            error_message = "Credenciales incorrectas. Verifique el usuario y la contraseña."

    next_param = request.GET.get('next', '')
    return render(request, 'empleado/login.html', {
        'error_message': error_message,
        'next': next_param
    })


def logout_view(request):
    """Cierra la sesión del administrador y redirige al login."""
    logout(request)
    messages.info(request, "Sesión cerrada correctamente.")
    return redirect('login')


# ==============================================================================
# VISTA PÚBLICA DE CARNET (ESCANEO QR)
# ==============================================================================

def detalles_empleado(request, id):
    """
    Vista pública de la credencial digital (acceso mediante escaneo de código QR).
    NO requiere login para que clientes, proveedores e inspectores puedan verificar
    la identidad del colaborador escaneando el carnet físico.
    """
    empleado = get_empleado_by_identifier(id)

    # Opción de descargar vCard para guardar contacto instantáneo en el teléfono
    if request.GET.get('vcard') == '1':
        lines = [
            "BEGIN:VCARD",
            "VERSION:3.0",
            f"N:{empleado.apellido_empleado};{empleado.nombre_empleado};;;",
            f"FN:{empleado.nombre_completo}",
            "ORG:Grupo Nouma;",
            f"TITLE:{empleado.cargo_empleado}",
            f"EMAIL;TYPE=INTERNET,WORK:{empleado.email_empleado}",
            f"TEL;TYPE=WORK,VOICE:{empleado.telefono_empleado}",
            "URL:https://gruponouma.com",
            "NOTE:Credencial Digital Verificada por Grupo Nouma (Sistema Identiti)",
            "END:VCARD"
        ]
        response = HttpResponse("\r\n".join(lines), content_type="text/vcard; charset=utf-8")
        clean_name = empleado.nombre_completo.replace(" ", "_")
        response["Content-Disposition"] = f'attachment; filename="contacto_{clean_name}.vcf"'
        return response

    # Construir URL absoluta para compartir o verificar
    public_url = request.build_absolute_uri()

    context = {
        'empleado': empleado,
        'public_url': public_url,
    }
    return render(request, "empleado/detalles.html", context)


# ==============================================================================
# ADMINISTRACIÓN DE CARNETS (REQUIERE @login_required)
# ==============================================================================

@login_required(login_url='login')
def listar_empleados(request):
    """Panel de control principal: lista de carnets con buscador y métricas."""
    q = request.GET.get('q', '').strip()
    if q:
        empleados = Empleado.objects.filter(
            Q(nombre_empleado__icontains=q) |
            Q(apellido_empleado__icontains=q) |
            Q(cargo_empleado__icontains=q) |
            Q(email_empleado__icontains=q) |
            Q(telefono_empleado__icontains=q) |
            Q(codigo_empleado__icontains=q)
        )
    else:
        empleados = Empleado.objects.all()

    total_count = Empleado.objects.count()

    return render(request, 'empleado/lista_empleados.html', {
        'empleados': empleados,
        'q': q,
        'total_count': total_count,
    })


@login_required(login_url='login')
def registrar_empleado(request):
    """Registra un nuevo empleado con generación automática o carga de QR y logos."""
    if request.method == 'POST':
        nombre = request.POST.get('nombre_empleado', '').strip()
        apellido = request.POST.get('apellido_empleado', '').strip()
        email = request.POST.get('email_empleado', '').strip()
        genero = request.POST.get('genero_empleado', 'Otro')
        cargo = request.POST.get('cargo_empleado', '').strip()
        telefono = request.POST.get('telefono_empleado', '').strip()
        codigo_enviado = request.POST.get('codigo_empleado', '').strip()

        # Archivos principales
        foto_empleado = request.FILES.get('foto_empleado')
        if foto_empleado:
            foto_empleado = generate_unique_filename(foto_empleado)

        foto_qr = request.FILES.get('foto_qr')
        if foto_qr:
            foto_qr = generate_unique_filename(foto_qr)

        # Logos de empresas asociadas
        empresa_files = {}
        file_mapping = [
            ('fotos_empresa', 'foto_empresa'),
            ('2', 'foto_empresa2'),
            ('3', 'foto_empresa3'),
            ('4', 'foto_empresa4'),
            ('5', 'foto_empresa5'),
            ('6', 'foto_empresa6'),
            ('7', 'foto_empresa7'),
            ('8', 'foto_empresa8'),
            ('9', 'foto_empresa9'),
            ('0', 'foto_empresa0'),
        ]
        for form_key, model_field in file_mapping:
            uploaded = request.FILES.get(form_key)
            if uploaded:
                empresa_files[model_field] = generate_unique_filename(uploaded)

        empleado = Empleado(
            nombre_empleado=nombre,
            apellido_empleado=apellido,
            email_empleado=email,
            genero_empleado=genero,
            cargo_empleado=cargo,
            telefono_empleado=telefono,
            codigo_empleado=codigo_enviado or None,
            foto_empleado=foto_empleado,
            foto_qr=foto_qr,
            **empresa_files
        )
        empleado.save()

        # Si no se cargó una imagen manual de código QR, generarla automáticamente apuntando al carnet
        if not empleado.foto_qr:
            detalles_path = reverse('detalles_empleado', kwargs={'id': empleado.codigo_credencial})
            absolute_url = request.build_absolute_uri(detalles_path)
            qr_file = build_qr_code_file(absolute_url)
            if qr_file:
                empleado.foto_qr.save(qr_file.name, qr_file, save=True)

        messages.success(request, f"Carnet de {empleado.nombre_completo} ({empleado.codigo_credencial}) creado exitosamente.")
        return redirect('listar_empleados')

    return render(request, 'empleado/form_empleado.html')


@login_required(login_url='login')
def actualizar_empleado(request, id):
    """Actualiza datos, código, fotos y empresas de un carnet existente."""
    empleado = get_empleado_by_identifier(id)

    if request.method == 'POST':
        empleado.nombre_empleado = request.POST.get('nombre_empleado', '').strip()
        empleado.apellido_empleado = request.POST.get('apellido_empleado', '').strip()
        empleado.email_empleado = request.POST.get('email_empleado', '').strip()
        empleado.genero_empleado = request.POST.get('genero_empleado', empleado.genero_empleado)
        empleado.cargo_empleado = request.POST.get('cargo_empleado', '').strip()
        empleado.telefono_empleado = request.POST.get('telefono_empleado', '').strip()

        # Actualizar código personalizado (ej. GN-000033 o 33)
        codigo_enviado = request.POST.get('codigo_empleado', '').strip()
        empleado.codigo_empleado = codigo_enviado if codigo_enviado else None

        # Actualizar foto de perfil si se envió nueva
        if 'foto_empleado' in request.FILES:
            empleado.foto_empleado = generate_unique_filename(request.FILES['foto_empleado'])

        # Actualizar QR si se envió nueva imagen manual o si se solicita regenerar
        if 'foto_qr' in request.FILES:
            empleado.foto_qr = generate_unique_filename(request.FILES['foto_qr'])
        elif request.POST.get('regenerar_qr') == '1' or not empleado.foto_qr:
            detalles_path = reverse('detalles_empleado', kwargs={'id': empleado.codigo_credencial})
            absolute_url = request.build_absolute_uri(detalles_path)
            qr_file = build_qr_code_file(absolute_url)
            if qr_file:
                empleado.foto_qr.save(qr_file.name, qr_file, save=False)

        # Actualizar empresas
        file_mapping = [
            ('fotos_empresa', 'foto_empresa'),
            ('2', 'foto_empresa2'),
            ('3', 'foto_empresa3'),
            ('4', 'foto_empresa4'),
            ('5', 'foto_empresa5'),
            ('6', 'foto_empresa6'),
            ('7', 'foto_empresa7'),
            ('8', 'foto_empresa8'),
            ('9', 'foto_empresa9'),
            ('0', 'foto_empresa0'),
        ]
        for form_key, model_field in file_mapping:
            if form_key in request.FILES:
                setattr(empleado, model_field, generate_unique_filename(request.FILES[form_key]))

        empleado.save()
        messages.success(request, f"Carnet de {empleado.nombre_completo} ({empleado.codigo_credencial}) actualizado correctamente.")
        return redirect('listar_empleados')

    return render(request, 'empleado/form_update.html', {'empleado': empleado})


@login_required(login_url='login')
def eliminar_empleado(request, id):
    """Elimina el carnet de un empleado tras confirmación."""
    if request.method == 'POST':
        empleado = get_empleado_by_identifier(id)
        nombre = empleado.nombre_completo
        empleado.delete()
        messages.success(request, f"El carnet de {nombre} fue eliminado correctamente.")
    return redirect('listar_empleados')

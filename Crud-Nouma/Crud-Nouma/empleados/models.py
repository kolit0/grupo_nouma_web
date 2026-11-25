from django.db import models

# Definir una tupla con los valores del select genero_empleado
generos = (
    ("Masculino", "Masculino"),
    ("Femenino", "Femenino"),
    ("Otro", "Otro"),
)


class Empleado(models.Model):
    nombre_empleado = models.CharField(max_length=200)
    apellido_empleado = models.CharField(max_length=100)
    email_empleado = models.EmailField(max_length=50)
    telefono_empleado = models.CharField(max_length=200)
    cargo_empleado = models.CharField(max_length=200)
    genero_empleado = models.CharField(max_length=80, choices=generos)
    foto_empleado = models.ImageField(
        upload_to='fotos_empleados/', null=True, blank=True)
    foto_qr = models.ImageField(
        upload_to='fotos_qr/', null=True, blank=True)
    foto_empresa = models.ImageField(
        upload_to='fotos_empresa/', null=True, blank=True)
    foto_empresa2 = models.ImageField(
        upload_to='2/', null=True, blank=True)
    foto_empresa3 = models.ImageField(
        upload_to='3/', null=True, blank=True)
    foto_empresa4 = models.ImageField(
        upload_to='4/', null=True, blank=True)
    foto_empresa5 = models.ImageField(
        upload_to='5/', null=True, blank=True)
    foto_empresa6 = models.ImageField(
        upload_to='6/', null=True, blank=True)
    foto_empresa7 = models.ImageField(
        upload_to='7/', null=True, blank=True)
    foto_empresa8 = models.ImageField(
        upload_to='8/', null=True, blank=True)
    foto_empresa9 = models.ImageField(
        upload_to='9/', null=True, blank=True)
    foto_empresa0 = models.ImageField(
        upload_to='0/', null=True, blank=True)
    codigo_empleado = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        db_index=True,
        verbose_name="Código de Credencial",
        help_text="Código único del carnet (ej. GN-000033 o 33). Si se deja vacío se asigna automáticamente."
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated = models.DateTimeField(auto_now_add=False, auto_now=True)

    def save(self, *args, **kwargs):
        """Normaliza el código si el usuario ingresa números o formatos con variantes (ej. gn....33 -> GN-000033)."""
        if self.codigo_empleado:
            import re
            c = str(self.codigo_empleado).strip()
            # Detecta números solos o con prefijo GN y separadores: '33', 'gn-33', 'gn....33', 'GN-000033'
            m = re.match(r'^(?:GN)?[\.\-_/\s]*(\d+)$', c, re.IGNORECASE)
            if m:
                self.codigo_empleado = f"GN-{int(m.group(1)):06d}"
            else:
                self.codigo_empleado = c.upper()
        else:
            self.codigo_empleado = None
        super().save(*args, **kwargs)

    def es_extension_valida(self):
        if not self.foto_empleado or not self.foto_empleado.name:
            return False
        extensiones_validas = ['.jpg', '.jpeg', '.png', '.gif', '.webp']
        return any(self.foto_empleado.name.lower().endswith(ext) for ext in extensiones_validas)

    def es_extension_valida_qr(self):
        if not self.foto_qr or not self.foto_qr.name:
            return False
        extensiones_validas_qr = ['.jpg', '.jpeg', '.png', '.gif', '.webp']
        return any(self.foto_qr.name.lower().endswith(ext) for ext in extensiones_validas_qr)

    @property
    def nombre_completo(self):
        return f"{self.nombre_empleado} {self.apellido_empleado}".strip()

    @property
    def codigo_credencial(self):
        """Devuelve el código formateado de la credencial (ej. GN-000033 o correlativo GN-00000X)."""
        if self.codigo_empleado and str(self.codigo_empleado).strip():
            val = str(self.codigo_empleado).strip().upper()
            import re
            m = re.match(r'^(?:GN)?[\.\-_/\s]*(\d+)$', val, re.IGNORECASE)
            if m:
                return f"GN-{int(m.group(1)):06d}"
            return val
        return f"GN-{self.id:06d}" if self.id else "GN-000000"

    @property
    def telefono_url(self):
        import re
        return re.sub(r"[^0-9+]", "", str(self.telefono_empleado or ""))

    @property
    def whatsapp_url(self):
        import re
        t = re.sub(r"[^0-9]", "", str(self.telefono_empleado or ""))
        if t.startswith("04"):
            t = "58" + t[1:]
        elif t.startswith("4"):
            t = "58" + t
        return f"https://wa.me/{t}" if t else None

    @property
    def empresas_fotos(self):
        """Devuelve la lista ordenada de imágenes de empresas asociadas que no estén vacías."""
        candidatas = [
            self.foto_empresa, self.foto_empresa2, self.foto_empresa3, self.foto_empresa4,
            self.foto_empresa5, self.foto_empresa6, self.foto_empresa7, self.foto_empresa8,
            self.foto_empresa9, self.foto_empresa0
        ]
        validas = []
        for f in candidatas:
            if f and hasattr(f, 'url') and f.name:
                validas.append(f)
        return validas

    def __str__(self):
        template = '{0.nombre_empleado} {0.apellido_empleado}'
        return template.format(self)

    """ la clase Meta dentro de un modelo se utiliza para proporcionar metadatos adicionales sobre el modelo."""
    class Meta:
        db_table = "empleados"
        ordering = ['-created_at']

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()

class Command(BaseCommand):
    help = 'Crea o actualiza el usuario administrador por defecto para Identiti'

    def handle(self, *args, **options):
        username = 'admin'
        password = 'Nouma2026*Admin'
        email = 'admin@gruponouma.com'

        user, created = User.objects.get_or_create(username=username, defaults={
            'email': email,
            'is_staff': True,
            'is_superuser': True,
        })
        user.set_password(password)
        user.is_staff = True
        user.is_superuser = True
        user.save()

        if created:
            self.stdout.write(self.style.SUCCESS(f"Usuario administrador '{username}' creado exitosamente."))
        else:
            self.stdout.write(self.style.SUCCESS(f"Contraseña de '{username}' actualizada exitosamente."))


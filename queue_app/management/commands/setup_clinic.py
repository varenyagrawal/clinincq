from django.core.management.base import BaseCommand
from django.contrib.auth.models import User


class Command(BaseCommand):
    help = "Create initial clinic users: admin, junior, senior"

    def handle(self, *args, **options):
        users = [
            ("admin", "admin1234", True),
            ("junior", "junior123", False),
            ("senior", "senior123", False),
        ]
        for username, password, is_super in users:
            if User.objects.filter(username=username).exists():
                self.stdout.write(f"  {username}: already exists, skipping.")
            else:
                if is_super:
                    User.objects.create_superuser(username=username, password=password, email="")
                else:
                    User.objects.create_user(username=username, password=password)
                self.stdout.write(self.style.SUCCESS(f"  {username}: created (password: {password})"))

        self.stdout.write(self.style.SUCCESS("\nSetup complete. Change all passwords immediately via /reset/ or /change-password/"))

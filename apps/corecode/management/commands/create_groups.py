# apps/corecode/management/commands/create_groups.py
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

class Command(BaseCommand):
    help = "Create default user groups: Head, Teacher, Parent, Admin"

    def handle(self, *args, **options):
        groups = ["Head", "Teacher", "Parent", "Admin"]
        for g in groups:
            group, created = Group.objects.get_or_create(name=g)
            if created:
                self.stdout.write(self.style.SUCCESS(f"Created group: {g}"))
            else:
                self.stdout.write(f"Group already exists: {g}")

        self.stdout.write(self.style.SUCCESS("Groups ready."))

# populate_students.py
import os
import django
import random
from datetime import date

# --- setup Django environment ---
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "school_app.settings")
django.setup()

from apps.students.models import Student
from apps.corecode.models import StudentClass

# --- ensure Class 1 to Class 7 exist ---
class_names = ["Class 1","Class 2","Class 3","Class 4","Class 5","Class 6","Class 7"]
classes = [StudentClass.objects.get_or_create(name=name)[0] for name in class_names]

# --- data pools ---
surnames = [
    "Ali","Mwita","John","Hassan","Lucas","Michael","Kimaro","Samson","Issa","Mashauri",
    "Mrema","Nuru","Baraka","Swalehe","Edward","Rehema","Juma","Kweka","Anthony","Mollel",
    "David","Peter","Simon","Mariam","Wilson","Anna","George","Zena","Musa","Rose",
    "Noel","Khadija","Erick","Joy","Brian","Lucy","Thomas","Salma","Frank","Esther",
    "Denis","Alice","Steven","Nasma","Caleb","Sophia","Victor","Winny","Ismail","Clara"
]

male_names = [
    "Joseph","Peter","Brian","Daniel","Hassan","Paul","Emmanuel","Victor","Salim","Joel",
    "Mark","Chris","Alex","Henry","Abdul","Patrick","Stanley","Oscar","Kevin","Leo",
    "Allan","Jonah","Sam","Farid"
]

female_names = [
    "Neema","Amina","Grace","Ruth","Joyce","Halima","Zainab","Agnes","Lilian","Prisca",
    "Janet","Noor","Faith","Asha","Beatrice","Fatma","Martha","Nancy","Joy","Miriam",
    "Latifa","Rachel","Helen","Monica"
]

# --- create 50 students ---
for i in range(1, 51):
    gender = random.choice(["male", "female"])
    firstname = random.choice(male_names if gender == "male" else female_names)

    Student.objects.create(
        current_status="active",
        registration_number=f"REG{i:03}",
        surname=surnames[i - 1],
        firstname=firstname,
        other_name="",
        gender=gender,
        date_of_birth=date(
            random.randint(2010, 2014),
            random.randint(1, 12),
            random.randint(1, 28)
        ),
        current_class=random.choice(classes),
        date_of_admission=date(2026, 1, 8),
        parent_mobile_number=f"2557{random.randint(10000000,99999999)}",
        address="Moshi",
        others=""
    )

print("✅ 50 students successfully created")

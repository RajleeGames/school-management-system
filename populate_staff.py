import os
import django
import random
from datetime import date

# --- setup Django environment ---
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "school_app.settings")
django.setup()

from apps.staffs.models import Staff

# --- Data pools ---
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

# --- Create 20 staff members ---
for i in range(1, 21):
    gender = random.choice(["male", "female"])
    firstname = random.choice(male_names if gender == "male" else female_names)

    Staff.objects.create(
        current_status="active",
        surname=surnames[i - 1],
        firstname=firstname,
        other_name="",
        gender=gender,
        date_of_birth=date(
            random.randint(1980, 2000),  # staff are older than students
            random.randint(1, 12),
            random.randint(1, 28)
        ),
        date_of_admission=date(2026, 1, 8),
        mobile_number=f"2557{random.randint(10000000,99999999)}",
        address="Moshi",
        others=""
    )

print("✅ 20 staff members successfully created")

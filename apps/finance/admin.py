from django.contrib import admin
from .models import Invoice, InvoiceItem, Receipt

class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 1

class ReceiptInline(admin.TabularInline):
    model = Receipt
    extra = 1

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('student', 'class_for', 'session', 'term', 'status', 'balance')
    search_fields = ('student__surname', 'student__firstname')
    list_filter = ('class_for', 'session', 'term', 'status')
    inlines = [InvoiceItemInline, ReceiptInline]

    def balance(self, obj):
        return obj.balance()
    balance.short_description = 'Balance'

@admin.register(InvoiceItem)
class InvoiceItemAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'description', 'amount')
    search_fields = ('description',)

@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'amount_paid', 'date_paid', 'comment')
    search_fields = ('comment',)
    list_filter = ('date_paid',)

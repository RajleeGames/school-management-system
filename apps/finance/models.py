# apps/finance/models.py
from decimal import Decimal
from django.db import models
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone

from apps.corecode.models import AcademicSession, AcademicTerm, StudentClass
from apps.students.models import Student


class Invoice(models.Model):
    student = models.ForeignKey(
        Student, on_delete=models.CASCADE, related_name="invoices"
    )
    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE)
    term = models.ForeignKey(AcademicTerm, on_delete=models.CASCADE)
    class_for = models.ForeignKey(StudentClass, on_delete=models.CASCADE)
    # Use DecimalField for money values. Adjust max_digits/decimal_places to your needs.
    balance_from_previous_term = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    status = models.CharField(
        max_length=20,
        choices=[("active", "Active"), ("closed", "Closed")],
        default="active",
    )

    class Meta:
        ordering = ["-id"]
        verbose_name = "Invoice"
        verbose_name_plural = "Invoices"

    def __str__(self):
        # show student and id for easier identification in admin
        return f"Invoice #{self.id} — {self.student}"

    # ----- Computed totals (use DB aggregation where possible) -----
    def amount_payable(self):
        """
        Sum of invoice items (does not include balance_from_previous_term).
        Returns Decimal.
        """
        agg = InvoiceItem.objects.filter(invoice=self).aggregate(total=Sum("amount"))
        total = agg["total"] or Decimal("0.00")
        return Decimal(total)

    def total_amount_payable(self):
        """
        Total payable including balance carried from previous term.
        """
        return Decimal(self.balance_from_previous_term or Decimal("0.00")) + self.amount_payable()

    def total_amount_paid(self):
        """
        Sum of receipts.amount_paid for this invoice.
        """
        agg = Receipt.objects.filter(invoice=self).aggregate(total=Sum("amount_paid"))
        total = agg["total"] or Decimal("0.00")
        return Decimal(total)

    def balance(self):
        """
        Return remaining balance: payable - paid.
        """
        return self.total_amount_payable() - self.total_amount_paid()

    # Properties for easier template usage: {{ inv.total_amount_payable }}, etc.
    @property
    def amount_payable_value(self):
        return self.amount_payable()

    @property
    def total_amount_payable_value(self):
        return self.total_amount_payable()

    @property
    def total_amount_paid_value(self):
        return self.total_amount_paid()

    @property
    def balance_value(self):
        return self.balance()

    def get_absolute_url(self):
        """
        Keep the name used by your urls.py: 'invoice-detail'
        """
        return reverse("invoice-detail", kwargs={"pk": self.pk})


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="items"
    )
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        verbose_name = "Invoice Item"
        verbose_name_plural = "Invoice Items"

    def __str__(self):
        return f"{self.description} — {self.amount}"


class Receipt(models.Model):
    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="receipts"
    )
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    date_paid = models.DateField(default=timezone.now)
    comment = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-date_paid"]
        verbose_name = "Receipt"
        verbose_name_plural = "Receipts"

    def __str__(self):
        return f"Receipt #{self.id} on {self.date_paid} — {self.amount_paid}"

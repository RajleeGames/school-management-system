# apps/finance/views.py
import json
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render, get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import DetailView, ListView
from django.views.generic.edit import CreateView, DeleteView, UpdateView

from apps.students.models import Student
# If Parent is in another app, adjust accordingly; this code expects user.parent_profile relation

from .forms import InvoiceItemFormset, InvoiceReceiptFormSet, Invoices
from .models import Invoice, InvoiceItem, Receipt


# ---------------------- Role helpers ----------------------
PAYMENT_ROLE_NAMES = ["Head", "Staff", "Secretary", "Admin"]


def _user_in_groups(user, group_names):
    return user.groups.filter(name__in=group_names).exists()


def _is_payment_user(user):
    """Users allowed to view/manage all invoices and receipts."""
    return user.is_superuser or _user_in_groups(user, PAYMENT_ROLE_NAMES)


def _is_parent_user(user):
    """Detect parent: app expects user.parent_profile pointing to Parent profile."""
    try:
        return hasattr(user, "parent_profile") and user.parent_profile is not None
    except Exception:
        return False


def _parent_students(user):
    """Return queryset/list of students linked to this parent, else empty queryset."""
    if not _is_parent_user(user):
        return Student.objects.none()
    try:
        return user.parent_profile.students.all()
    except Exception:
        return Student.objects.none()


# ---------------------- Views ----------------------
class InvoiceListView(LoginRequiredMixin, ListView):
    model = Invoice
    template_name = "finance/invoice_list.html"
    context_object_name = "invoices"
    paginate_by = 25

    def get_queryset(self):
        user = self.request.user
        qs = Invoice.objects.select_related("student", "session", "term", "class_for").all().order_by("-id")

        # Payment roles: all invoices
        if _is_payment_user(user):
            return qs

        # Parents: only their child(ren)'s invoices
        if _is_parent_user(user):
            students = _parent_students(user)
            return qs.filter(student__in=students)

        # Teachers and other roles: NO access to payment info
        return Invoice.objects.none()


class InvoiceCreateView(LoginRequiredMixin, CreateView):
    model = Invoice
    fields = "__all__"
    success_url = reverse_lazy("invoice-list")

    def dispatch(self, request, *args, **kwargs):
        if not _is_payment_user(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(InvoiceCreateView, self).get_context_data(**kwargs)
        if self.request.POST:
            context["items"] = InvoiceItemFormset(self.request.POST, prefix="invoiceitem_set")
        else:
            context["items"] = InvoiceItemFormset(prefix="invoiceitem_set")
        return context

    def form_valid(self, form):
        """
        We validate form and items formset together. Use hidden 'student' input
        to set the invoice.student safely.
        """
        # instantiate formset from POST (get_context_data does this too)
        context = self.get_context_data()
        formset = context["items"]

        # read selected student id from hidden input
        student_id = self.request.POST.get("student")
        if not student_id:
            form.add_error(None, "Please select a student using the search box.")
            return self.form_invalid(form)

        try:
            student = Student.objects.select_related("current_class").get(pk=int(student_id))
        except (Student.DoesNotExist, ValueError):
            form.add_error(None, "Selected student not found.")
            return self.form_invalid(form)

        # validate both form and formset before saving
        if not form.is_valid() or not formset.is_valid():
            # Let Django show errors in template
            return self.form_invalid(form)

        # set the instance fields and save atomically
        try:
            with transaction.atomic():
                form.instance.student = student
                if not form.instance.class_for and getattr(student, "current_class", None):
                    form.instance.class_for = student.current_class
                self.object = form.save()
                # attach formset and save items
                formset.instance = self.object
                formset.save()
        except Exception as exc:
            # roll back and show error
            form.add_error(None, f"Error saving invoice: {exc}")
            return self.form_invalid(form)

        # success
        return super().form_valid(form)

from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.generic import DetailView

from .models import Invoice, Receipt
from .forms import InvoiceReceiptFormSet, InvoiceItemFormset


class InvoiceDetailView(DetailView):
    model = Invoice
    template_name = "finance/invoice_detail.html"

    receipt_prefix = "receipts"

    # -------------------------
    # GET
    # -------------------------
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invoice = self.object

        context["receipt_formset"] = InvoiceReceiptFormSet(
            instance=invoice,
            prefix=self.receipt_prefix,
        )

        context["item_formset"] = InvoiceItemFormset(
            instance=invoice
        )

        context["receipts"] = Receipt.objects.filter(
            invoice=invoice
        ).order_by("-date_paid")

        context["can_manage_payments"] = _is_payment_user(self.request.user)
        context["today"] = timezone.localdate().isoformat()

        return context

    # -------------------------
    # POST
    # -------------------------
    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        invoice = self.object

        if not _is_payment_user(request.user):
            raise PermissionDenied("You are not allowed to manage payments.")

        # ==========================================================
        # 1️⃣ EDIT / DELETE RECEIPTS (FORMSET)
        # ==========================================================
        if f"{self.receipt_prefix}-TOTAL_FORMS" in request.POST:
            receipt_formset = InvoiceReceiptFormSet(
                request.POST,
                instance=invoice,
                prefix=self.receipt_prefix,
            )

            if receipt_formset.is_valid():
                receipt_formset.save()  # <-- DELETE happens here
                messages.success(request, "Receipts updated successfully.")
                return redirect("invoice-detail", pk=invoice.pk)

            # If invalid, re-render page with errors
            messages.error(request, "Please fix the errors below.")
            context = self.get_context_data()
            context["receipt_formset"] = receipt_formset
            return self.render_to_response(context)

        # ==========================================================
        # 2️⃣ QUICK ADD SINGLE PAYMENT
        # ==========================================================
        if "amount_paid_single" in request.POST:
            amount_raw = request.POST.get("amount_paid_single", "").strip()
            date_raw = request.POST.get("date_paid_single", "").strip()
            comment = request.POST.get("comment_single", "").strip()

            amount_raw = amount_raw.replace(",", "").replace(" ", "")

            try:
                amount = Decimal(amount_raw)
                if amount <= 0:
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                messages.error(request, "Enter a valid payment amount.")
                return redirect("invoice-detail", pk=invoice.pk)

            date_paid = parse_date(date_raw) if date_raw else timezone.localdate()
            if not date_paid:
                date_paid = timezone.localdate()

            Receipt.objects.create(
                invoice=invoice,
                amount_paid=amount,
                date_paid=date_paid,
                comment=comment,
            )

            messages.success(
                request,
                f"Payment of {amount:,.0f} saved successfully."
            )
            return redirect("invoice-detail", pk=invoice.pk)

        # ==========================================================
        # 3️⃣ UNKNOWN POST
        # ==========================================================
        raise PermissionDenied("Invalid submission.")

class InvoiceUpdateView(LoginRequiredMixin, UpdateView):
    model = Invoice
    fields = ["student", "session", "term", "class_for", "balance_from_previous_term", "status"]
    success_url = reverse_lazy("invoice-list")

    def dispatch(self, request, *args, **kwargs):
        if not _is_payment_user(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(InvoiceUpdateView, self).get_context_data(**kwargs)
        if self.request.POST:
            context["receipts"] = InvoiceReceiptFormSet(self.request.POST, instance=self.object)
            context["items"] = InvoiceItemFormset(self.request.POST, instance=self.object)
        else:
            context["receipts"] = InvoiceReceiptFormSet(instance=self.object)
            context["items"] = InvoiceItemFormset(instance=self.object)
        return context

    def form_valid(self, form):
        context = self.get_context_data()
        formset = context["receipts"]
        itemsformset = context["items"]
        if form.is_valid() and formset.is_valid() and itemsformset.is_valid():
            form.save()
            formset.save()
            itemsformset.save()
            return super().form_valid(form)
        return self.form_invalid(form)


class InvoiceDeleteView(LoginRequiredMixin, DeleteView):
    model = Invoice
    success_url = reverse_lazy("invoice-list")

    def dispatch(self, request, *args, **kwargs):
        if not _is_payment_user(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class ReceiptCreateView(LoginRequiredMixin, CreateView):
    model = Receipt
    fields = ["amount_paid", "date_paid", "comment"]
    success_url = reverse_lazy("invoice-list")

    def dispatch(self, request, *args, **kwargs):
        # only payment users can create receipts
        if not _is_payment_user(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        invoice_pk = self.request.GET.get("invoice")
        if not invoice_pk:
            raise PermissionDenied
        invoice = get_object_or_404(Invoice, pk=invoice_pk)

        # double-check: only payment users may attach receipts
        if not _is_payment_user(self.request.user):
            raise PermissionDenied

        obj = form.save(commit=False)
        obj.invoice = invoice
        obj.save()
        return redirect("invoice-list")

    def get_context_data(self, **kwargs):
        context = super(ReceiptCreateView, self).get_context_data(**kwargs)
        invoice_pk = self.request.GET.get("invoice")
        context["invoice"] = get_object_or_404(Invoice, pk=invoice_pk) if invoice_pk else None
        return context


class ReceiptUpdateView(LoginRequiredMixin, UpdateView):
    model = Receipt
    fields = ["amount_paid", "date_paid", "comment"]
    success_url = reverse_lazy("invoice-list")

    def dispatch(self, request, *args, **kwargs):
        if not _is_payment_user(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class ReceiptDeleteView(LoginRequiredMixin, DeleteView):
    model = Receipt
    success_url = reverse_lazy("invoice-list")

    def dispatch(self, request, *args, **kwargs):
        if not _is_payment_user(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


@login_required
def bulk_invoice(request):
    if not _is_payment_user(request.user):
        messages.error(request, "You are not authorized to perform bulk invoicing.")
        return redirect("invoice-list")
    return render(request, "finance/bulk_invoice.html")


# ---------------------- AJAX: student search for autocomplete ----------------------
@login_required
def search_student_ajax(request):
    """
    Returns a JSON list of students matching the query (for jQuery UI Autocomplete).
    Each item: {"label": "Firstname Lastname (reg_no)", "value": student_id, "current_class": "ClassName"}
    """
    term = (request.GET.get("term", "") or "").strip()
    results = []

    if term:
        # search in firstname, surname and registration_number
        students = (
            Student.objects.filter(firstname__icontains=term)
            | Student.objects.filter(surname__icontains=term)
            | Student.objects.filter(registration_number__icontains=term)
        )
        students = students.distinct().select_related("current_class")[:15]

        for s in students:
            results.append(
                {
                    "label": f"{s.firstname} {s.surname} ({s.registration_number})",
                    "value": s.id,
                    "current_class": s.current_class.name if s.current_class else "",
                }
            )

    return JsonResponse(results, safe=False)

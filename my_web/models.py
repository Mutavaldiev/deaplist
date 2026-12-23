from django.contrib.auth.models import AbstractUser
from django.db import models
from django.conf import settings





class CustomUser(AbstractUser):
    shopname = models.CharField(max_length=100) 

    def __str__(self):
        return self.shopname







class Debt(models.Model):
    STATUS_CHOICES = [
        ("unpaid", "Unpaid"),
        ("paid", "Paid"),
    ]

    shop = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="debts",)
    customer_name = models.CharField(max_length=100)  
    phone = models.CharField(max_length=20, blank=True)  
    amount = models.DecimalField(max_digits=10, decimal_places=2)  
    note = models.CharField(max_length=255, blank=True)  
    created_at = models.DateTimeField(auto_now_add=True)  
    due_date = models.DateField()  
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="unpaid")
    paid_at = models.DateTimeField(null=True, blank=True)  

    class Meta:
        ordering = ["-created_at"]  

    def __str__(self):
        return f"{self.customer_name} - {self.amount}"



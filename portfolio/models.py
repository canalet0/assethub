from decimal import Decimal

from django.db import models


class AssetClass(models.TextChoices):
    STOCK = "STOCK", "Ação"
    REIT = "REIT", "FII"
    ETF = "ETF", "ETF"
    BDR = "BDR", "BDR"
    FIXED_INCOME = "FIXED_INCOME", "Renda Fixa"
    CRYPTO = "CRYPTO", "Cripto"
    CUSTOM = "CUSTOM", "Personalizado"


class Asset(models.Model):
    ticker = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=200)
    asset_class = models.CharField(max_length=20, choices=AssetClass.choices)
    sector = models.CharField(max_length=100, blank=True)
    broker = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["ticker"]

    def __str__(self) -> str:
        return f"{self.ticker} — {self.name}"


class TransactionType(models.TextChoices):
    BUY = "BUY", "Compra"
    SELL = "SELL", "Venda"


class Transaction(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="transactions")
    transaction_type = models.CharField(max_length=4, choices=TransactionType.choices)
    date = models.DateField()
    quantity = models.DecimalField(max_digits=18, decimal_places=8)
    price = models.DecimalField(max_digits=18, decimal_places=8)
    fees = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.transaction_type} {self.quantity} {self.asset.ticker} @ {self.price}"

    @property
    def total_value(self) -> Decimal:
        return self.quantity * self.price + self.fees

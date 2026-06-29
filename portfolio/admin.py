from django.contrib import admin

from portfolio.models import Asset, Transaction


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ["ticker", "name", "asset_class", "sector", "broker"]
    search_fields = ["ticker", "name"]
    list_filter = ["asset_class", "broker"]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ["asset", "transaction_type", "date", "quantity", "price", "fees"]
    list_filter = ["transaction_type", "asset__asset_class"]
    search_fields = ["asset__ticker"]

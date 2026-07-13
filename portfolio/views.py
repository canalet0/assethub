from decimal import Decimal
from typing import Any

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from portfolio.forms import AssetForm, TransactionForm
from portfolio.models import Asset, Transaction
from portfolio.services import calculate_portfolio_summary, calculate_position, get_quote


def dashboard(request: HttpRequest) -> HttpResponse:
    assets = Asset.objects.prefetch_related("transactions").all()
    positions: list[dict[str, Any]] = []

    for asset in assets:
        position = calculate_position(asset)
        if position["quantity"] <= 0:
            continue
        quote = get_quote(asset.ticker)
        if quote:
            current_price = Decimal(str(quote.get("regularMarketPrice", 0)))
            position["current_price"] = current_price
            position["current_value"] = current_price * position["quantity"]
        else:
            position["current_price"] = position["avg_price"]
            position["current_value"] = position["total_cost"]
        position["gain_loss"] = position["current_value"] - position["total_cost"]
        position["gain_loss_pct"] = (
            position["gain_loss"] / position["total_cost"] * 100 if position["total_cost"] > 0 else Decimal("0")
        )
        positions.append(position)

    summary = calculate_portfolio_summary(positions)

    sorted_positions = sorted(positions, key=lambda p: p["current_value"], reverse=True)
    allocation_labels = [p["asset"].ticker for p in sorted_positions]
    allocation_data = [float(p["current_value"]) for p in sorted_positions]

    class_data: dict[str, float] = {}
    for p in positions:
        cls = p["asset"].get_asset_class_display()
        class_data[cls] = class_data.get(cls, 0) + float(p["current_value"])
    sorted_class = sorted(class_data.items(), key=lambda x: x[1], reverse=True)
    class_labels = [item[0] for item in sorted_class]

    return render(
        request,
        "portfolio/dashboard.html",
        {
            "positions": positions,
            "summary": summary,
            "allocation_labels": allocation_labels,
            "allocation_data": allocation_data,
            "class_labels": class_labels,
            "class_data": [item[1] for item in sorted_class],
        },
    )


def asset_list(request: HttpRequest) -> HttpResponse:
    assets = Asset.objects.all()
    return render(request, "portfolio/asset_list.html", {"assets": assets})


def asset_create(request: HttpRequest) -> HttpResponse:
    form = AssetForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("portfolio:asset_list")
    return render(request, "portfolio/asset_form.html", {"form": form, "title": "Novo Ativo"})


def asset_edit(request: HttpRequest, pk: int) -> HttpResponse:
    asset = get_object_or_404(Asset, pk=pk)
    form = AssetForm(request.POST or None, instance=asset)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("portfolio:asset_list")
    return render(request, "portfolio/asset_form.html", {"form": form, "title": "Editar Ativo"})


@require_http_methods(["POST"])
def asset_delete(request: HttpRequest, pk: int) -> HttpResponse:
    asset = get_object_or_404(Asset, pk=pk)
    asset.delete()
    return redirect("portfolio:asset_list")


def transaction_list(request: HttpRequest, asset_pk: int) -> HttpResponse:
    asset = get_object_or_404(Asset, pk=asset_pk)
    transactions = asset.transactions.all()

    position = calculate_position(asset)
    quote = get_quote(asset.ticker)
    if quote:
        current_price = Decimal(str(quote.get("regularMarketPrice", 0)))
        position["current_price"] = current_price
        position["current_value"] = current_price * position["quantity"]
    else:
        position["current_price"] = position["avg_price"]
        position["current_value"] = position["total_cost"]

    all_assets = Asset.objects.prefetch_related("transactions").all()
    portfolio_total = Decimal("0")
    for a in all_assets:
        pos = calculate_position(a)
        if pos["quantity"] <= 0:
            continue
        q = get_quote(a.ticker)
        if q:
            portfolio_total += Decimal(str(q.get("regularMarketPrice", 0))) * pos["quantity"]
        else:
            portfolio_total += pos["total_cost"]

    position["portfolio_pct"] = (
        position["current_value"] / portfolio_total * 100 if portfolio_total > 0 else Decimal("0")
    )

    return render(
        request,
        "portfolio/transaction_list.html",
        {"asset": asset, "transactions": transactions, "position": position},
    )


def transaction_create(request: HttpRequest, asset_pk: int) -> HttpResponse:
    asset = get_object_or_404(Asset, pk=asset_pk)
    form = TransactionForm(request.POST or None, initial={"asset": asset})
    if request.method == "POST" and form.is_valid():
        tx = form.save(commit=False)
        tx.asset = asset
        tx.save()
        return redirect("portfolio:transaction_list", asset_pk=asset.pk)
    return render(
        request,
        "portfolio/transaction_form.html",
        {"form": form, "asset": asset, "title": "Nova Transação"},
    )


def transaction_edit(request: HttpRequest, asset_pk: int, pk: int) -> HttpResponse:
    asset = get_object_or_404(Asset, pk=asset_pk)
    tx = get_object_or_404(Transaction, pk=pk, asset=asset)
    form = TransactionForm(request.POST or None, instance=tx)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("portfolio:transaction_list", asset_pk=asset.pk)
    return render(
        request,
        "portfolio/transaction_form.html",
        {"form": form, "asset": asset, "title": "Editar Transação"},
    )


@require_http_methods(["POST"])
def transaction_delete(request: HttpRequest, asset_pk: int, pk: int) -> HttpResponse:
    asset = get_object_or_404(Asset, pk=asset_pk)
    tx = get_object_or_404(Transaction, pk=pk, asset=asset)
    tx.delete()
    return redirect("portfolio:transaction_list", asset_pk=asset.pk)

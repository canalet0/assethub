from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from django.test import Client
from django.urls import reverse

from portfolio.models import Asset, AssetClass, Transaction, TransactionType
from portfolio.services import calculate_portfolio_summary, calculate_position, get_quote

# --- Fixtures ---


@pytest.fixture
def asset(db: None) -> Asset:
    return Asset.objects.create(
        ticker="PETR4",
        name="Petrobras PN",
        asset_class=AssetClass.STOCK,
        broker="XP",
    )


@pytest.fixture
def buy_transaction(asset: Asset) -> Transaction:
    return Transaction.objects.create(
        asset=asset,
        transaction_type=TransactionType.BUY,
        date="2024-01-10",
        quantity=Decimal("100"),
        price=Decimal("35.00"),
        fees=Decimal("5.00"),
    )


# --- Model tests ---


@pytest.mark.django_db
class TestAsset:
    def test_str(self, asset: Asset) -> None:
        assert str(asset) == "PETR4 — Petrobras PN"

    def test_ordering(self, db: None) -> None:
        Asset.objects.create(ticker="VALE3", name="Vale", asset_class=AssetClass.STOCK)
        Asset.objects.create(ticker="ABEV3", name="Ambev", asset_class=AssetClass.STOCK)
        tickers = list(Asset.objects.values_list("ticker", flat=True))
        assert tickers == sorted(tickers)


@pytest.mark.django_db
class TestTransaction:
    def test_total_value(self, buy_transaction: Transaction) -> None:
        assert buy_transaction.total_value == Decimal("3505.00")

    def test_str(self, buy_transaction: Transaction) -> None:
        assert "PETR4" in str(buy_transaction)
        assert "BUY" in str(buy_transaction)


# --- Service tests ---


@pytest.mark.django_db
class TestCalculatePosition:
    def test_buy_only(self, asset: Asset, buy_transaction: Transaction) -> None:
        position = calculate_position(asset)
        assert position["quantity"] == Decimal("100")
        assert position["total_cost"] == Decimal("3505.00")

    def test_buy_and_sell(self, asset: Asset, buy_transaction: Transaction) -> None:
        Transaction.objects.create(
            asset=asset,
            transaction_type=TransactionType.SELL,
            date="2024-06-01",
            quantity=Decimal("40"),
            price=Decimal("40.00"),
            fees=Decimal("2.00"),
        )
        position = calculate_position(asset)
        assert position["quantity"] == Decimal("60")

    def test_empty_position(self, asset: Asset) -> None:
        position = calculate_position(asset)
        assert position["quantity"] == Decimal("0")
        assert position["avg_price"] == Decimal("0")


class TestCalculatePortfolioSummary:
    def test_gain(self) -> None:
        positions = [
            {"total_cost": Decimal("1000"), "current_value": Decimal("1200")},
            {"total_cost": Decimal("500"), "current_value": Decimal("600")},
        ]
        summary = calculate_portfolio_summary(positions)
        assert summary["total_cost"] == Decimal("1500")
        assert summary["total_current"] == Decimal("1800")
        assert summary["gain_loss"] == Decimal("300")

    def test_loss(self) -> None:
        positions = [{"total_cost": Decimal("1000"), "current_value": Decimal("800")}]
        summary = calculate_portfolio_summary(positions)
        assert summary["gain_loss"] == Decimal("-200")

    def test_empty(self) -> None:
        summary = calculate_portfolio_summary([])
        assert summary["total_cost"] == 0
        assert summary["gain_loss_pct"] == Decimal("0")


class TestGetQuote:
    def test_success(self) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {"results": [{"regularMarketPrice": 35.50, "symbol": "PETR4"}]}
        with patch("portfolio.services.requests.get", return_value=mock_response):
            result = get_quote("PETR4")
        assert result is not None
        assert result["regularMarketPrice"] == 35.50

    def test_network_error(self) -> None:
        import requests as req

        with patch("portfolio.services.requests.get", side_effect=req.RequestException):
            result = get_quote("PETR4")
        assert result is None

    def test_empty_results(self) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {"results": []}
        with patch("portfolio.services.requests.get", return_value=mock_response):
            result = get_quote("INVALID")
        assert result is None


# --- View / integration tests ---


@pytest.mark.django_db
class TestAssetViews:
    def test_asset_list(self, client: Client, asset: Asset) -> None:
        response = client.get(reverse("portfolio:asset_list"))
        assert response.status_code == 200
        assert b"PETR4" in response.content

    def test_asset_create(self, client: Client, db: None) -> None:
        response = client.post(
            reverse("portfolio:asset_create"),
            {
                "ticker": "VALE3",
                "name": "Vale ON",
                "asset_class": AssetClass.STOCK,
                "sector": "Mineração",
                "broker": "BTG",
                "notes": "",
            },
        )
        assert response.status_code == 302
        assert Asset.objects.filter(ticker="VALE3").exists()

    def test_asset_edit(self, client: Client, asset: Asset) -> None:
        response = client.post(
            reverse("portfolio:asset_edit", args=[asset.pk]),
            {
                "ticker": "PETR4",
                "name": "Petrobras PN Updated",
                "asset_class": AssetClass.STOCK,
                "sector": "",
                "broker": "",
                "notes": "",
            },
        )
        assert response.status_code == 302
        asset.refresh_from_db()
        assert asset.name == "Petrobras PN Updated"

    def test_asset_delete(self, client: Client, asset: Asset) -> None:
        response = client.post(reverse("portfolio:asset_delete", args=[asset.pk]))
        assert response.status_code == 302
        assert not Asset.objects.filter(pk=asset.pk).exists()


@pytest.mark.django_db
class TestTransactionViews:
    def test_transaction_list(self, client: Client, asset: Asset, buy_transaction: Transaction) -> None:
        response = client.get(reverse("portfolio:transaction_list", args=[asset.pk]))
        assert response.status_code == 200
        assert b"PETR4" in response.content

    def test_transaction_create(self, client: Client, asset: Asset) -> None:
        response = client.post(
            reverse("portfolio:transaction_create", args=[asset.pk]),
            {
                "transaction_type": TransactionType.BUY,
                "date": "2024-03-01",
                "quantity": "50",
                "price": "36.00",
                "fees": "2.50",
                "notes": "",
            },
        )
        assert response.status_code == 302
        assert asset.transactions.count() == 1

"""
Import transactions from B3/CEI movimentacao-YYYY.xlsx files.

Only rows with movement types that represent actual trades are imported:
  - Transferência - Liquidação  (standard equity/ETF/FII settlement)
  - Compra                      (Tesouro Direto purchases)
  - COMPRA / VENDA              (fixed income buy/sell)

Entrada/Saída determines direction: Credito → BUY, Debito → SELL.

Ticker parsing rules:
  - "TICKER - Name"             → ticker = first segment
  - "CDB - CODE - Issuer"       → ticker = second segment (the bond code)
  - No " - " separator          → full string is ticker (Tesouro Direto)

Stock lending (aluguel) filter:
  When a BTC (stock lending) contract is renewed, B3 generates:
    1. Empréstimo (Credito, qty > 0, no price) — new loan registered
    2. Transferência - Liquidação (Credito, WITH price) — settlement at
       market price (looks like a buy but is NOT one)

  Detection: a cross-file index of Empréstimo (Credito, qty > 0) dates is
  built for each ticker. Any Credito/Transferência - Liquidação whose date
  falls within LENDING_GAP_DAYS of an Empréstimo entry for the same ticker
  is treated as a lending return and skipped.

  The gap is bidirectional (±) and checked across ALL files so year-boundary
  renewals are caught correctly.

Assets are auto-created if they don't exist. Asset class is inferred from the
ticker suffix / product name. Existing transactions are matched by
(asset, date, type, quantity, price) so the command is safe to re-run.
"""

import glob
import os
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

import openpyxl
from django.core.management.base import BaseCommand, CommandError

from portfolio.models import Asset, AssetClass, Transaction, TransactionType

TRADE_MOVEMENTS = {"Transferência - Liquidação", "Compra", "COMPRA / VENDA"}

# A Credito/Transferência - Liquidação within this many days of an Empréstimo
# (Credito, qty > 0) with the same quantity is a lending return, not a real buy.
LENDING_GAP_DAYS = 3


def infer_asset_class(ticker: str, product: str) -> str:
    t = ticker.upper()
    p = product.upper()

    if p.startswith("TESOURO"):
        return AssetClass.FIXED_INCOME
    if any(t.startswith(prefix) for prefix in ("CDB", "LCA", "LCI", "LCE", "CRI", "CRA", "DEB")):
        return AssetClass.FIXED_INCOME
    if t.endswith("34") or t.endswith("35"):
        return AssetClass.BDR
    # FIIs end in 11 but so do some ETFs — product string helps distinguish
    if t.endswith("11"):
        lower = p.lower()
        if "fundo de índice" in lower or "etf" in lower or "fdo ind" in lower or "fdo inv ind" in lower:
            return AssetClass.ETF
        return AssetClass.REIT
    if t.startswith("HASH") or t.startswith("BITH"):
        return AssetClass.ETF  # crypto ETFs on B3
    return AssetClass.STOCK


def parse_product(raw: str) -> tuple[str, str]:
    """Return (ticker, name) from a raw Produto cell string."""
    raw = raw.strip()
    parts = raw.split(" - ", maxsplit=2)

    if len(parts) == 1:
        # e.g. "Tesouro IPCA+ 2026"
        return raw, raw

    first = parts[0].strip()

    # Fixed income: "CDB - CODE - Issuer" or "LCA - CODE - Issuer"
    fixed_income_prefixes = ("CDB", "LCA", "LCI", "LCE", "CRI", "CRA", "DEB", "LC")
    if first in fixed_income_prefixes and len(parts) >= 3:
        code = parts[1].strip()
        issuer = parts[2].strip()
        return code, f"{first} - {issuer}"

    # Standard: "TICKER - Full Name"
    name = " - ".join(parts[1:]).strip()
    return first, name


def parse_date(raw: Any) -> date | None:
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        try:
            d, m, y = raw.strip().split("/")
            return date(int(y), int(m), int(d))
        except (ValueError, AttributeError):
            return None
    return None


def parse_decimal(raw: Any) -> Decimal | None:
    if raw is None or raw == "-" or raw == "":
        return None
    try:
        return Decimal(str(raw))
    except InvalidOperation:
        return None


def build_lending_index(files: list[str]) -> dict[str, list[tuple[date, Decimal]]]:
    """
    Scan all files and return ticker → list of (date, qty) tuples for every
    Credito/Empréstimo entry with qty > 0 (lending contract registrations).

    A Credito/Transferência - Liquidação is a lending return (not a real buy)
    when a matching Empréstimo entry exists within LENDING_GAP_DAYS with the
    SAME quantity. Requiring the same quantity avoids false positives when
    a new tranche is being bought at the same time an unrelated lending lot
    is being renewed.
    """
    index: dict[str, list[tuple[date, Decimal]]] = defaultdict(list)
    for path in files:
        if not os.path.exists(path):
            continue
        try:
            wb = openpyxl.load_workbook(path, data_only=True)
        except Exception:
            continue
        if "Movimentação" not in wb.sheetnames:
            continue
        for row in wb["Movimentação"].iter_rows(min_row=2, values_only=True):
            if len(row) < 8:
                continue
            entrada_saida, raw_date, mov, produto, _inst, raw_qty, _price, _valor = row[:8]
            if str(mov).strip() != "Empréstimo":
                continue
            if str(entrada_saida).strip().lower() != "credito":
                continue
            qty = parse_decimal(raw_qty)
            if qty is None or qty <= 0:
                continue
            tx_date = parse_date(raw_date)
            if tx_date is None or not produto:
                continue
            ticker, _ = parse_product(str(produto))
            index[ticker].append((tx_date, qty))
    return dict(index)


def is_lending_return(
    ticker: str, tx_date: date, qty: Decimal, lending_index: dict[str, list[tuple[date, Decimal]]]
) -> bool:
    """
    True if an Empréstimo entry exists for this ticker within LENDING_GAP_DAYS
    with the same quantity as the candidate transaction.
    """
    for emp_date, emp_qty in lending_index.get(ticker, []):
        if abs((tx_date - emp_date).days) <= LENDING_GAP_DAYS and emp_qty == qty:
            return True
    return False


class Command(BaseCommand):
    help = "Import transactions from B3/CEI movimentacao-YYYY.xlsx files"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "files",
            nargs="*",
            help="One or more .xlsx files to import. Defaults to private-data/movimentacao-*.xlsx",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Parse and report what would be imported without saving anything",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        files: list[str] = options["files"]
        dry_run: bool = options["dry_run"]

        if not files:
            files = sorted(glob.glob("private-data/movimentacao-*.xlsx"))

        if not files:
            raise CommandError("No movimentacao-*.xlsx files found in private-data/")

        # Build lending index across ALL files upfront so year-boundary renewals
        # (Empréstimo in Dec, settlement Credito in Jan of the next file) are caught.
        lending_index = build_lending_index(files)

        total_created = 0
        total_skipped = 0
        total_assets_created = 0
        total_lending_skipped = 0

        for path in files:
            if not os.path.exists(path):
                self.stderr.write(f"File not found: {path}")
                continue

            created, skipped, assets_created, lending_skipped = self._import_file(
                path, dry_run, lending_index
            )
            total_created += created
            total_skipped += skipped
            total_assets_created += assets_created
            total_lending_skipped += lending_skipped

        label = "[DRY RUN] " if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{label}Done. "
                f"Assets created: {total_assets_created}  "
                f"Transactions imported: {total_created}  "
                f"Skipped (already exist): {total_skipped}  "
                f"Skipped (lending returns): {total_lending_skipped}"
            )
        )

    def _import_file(
        self, path: str, dry_run: bool, lending_index: dict[str, list[tuple[date, Decimal]]]
    ) -> tuple[int, int, int, int]:
        self.stdout.write(f"Processing {path} ...")

        try:
            wb = openpyxl.load_workbook(path, data_only=True)
        except Exception as exc:
            self.stderr.write(f"  Could not open {path}: {exc}")
            return 0, 0, 0, 0

        if "Movimentação" not in wb.sheetnames:
            self.stderr.write(f"  Sheet 'Movimentação' not found in {path}, skipping")
            return 0, 0, 0, 0

        ws = wb["Movimentação"]
        created = skipped = assets_created = lending_skipped = 0

        for row in ws.iter_rows(min_row=2, values_only=True):
            if len(row) < 8:
                continue

            entrada_saida, raw_date, mov, produto, _inst, raw_qty, raw_price, _valor = row[:8]

            if not mov or mov.strip() not in TRADE_MOVEMENTS:
                continue
            if not produto:
                continue

            price = parse_decimal(raw_price)
            qty = parse_decimal(raw_qty)
            tx_date = parse_date(raw_date)

            if price is None or qty is None or tx_date is None or price <= 0 or qty <= 0:
                continue

            direction = str(entrada_saida or "").strip().lower()
            if direction == "credito":
                tx_type = TransactionType.BUY
            elif direction == "debito":
                tx_type = TransactionType.SELL
            else:
                continue

            ticker, name = parse_product(str(produto))

            # Skip Transferência - Liquidação rows that are lending rolls
            # (both the Credito return leg and the Debito exit leg)
            if mov.strip() == "Transferência - Liquidação":
                if is_lending_return(ticker, tx_date, qty, lending_index):
                    lending_skipped += 1
                    self.stdout.write(
                        f"  [LENDING SKIP] {tx_date} {ticker} qty={qty} price={price}"
                    )
                    continue

            asset_class = infer_asset_class(ticker, str(produto))

            if dry_run:
                self.stdout.write(
                    f"  [{tx_type}] {tx_date} {ticker:15s} qty={qty} price={price}"
                )
                created += 1
                continue

            asset, asset_new = Asset.objects.get_or_create(
                ticker=ticker,
                defaults={"name": name, "asset_class": asset_class},
            )
            if asset_new:
                assets_created += 1
                self.stdout.write(f"  Created asset: {ticker} ({asset_class})")

            exists = Transaction.objects.filter(
                asset=asset,
                date=tx_date,
                transaction_type=tx_type,
                quantity=qty,
                price=price,
            ).exists()

            if exists:
                skipped += 1
            else:
                Transaction.objects.create(
                    asset=asset,
                    transaction_type=tx_type,
                    date=tx_date,
                    quantity=qty,
                    price=price,
                )
                created += 1

        return created, skipped, assets_created, lending_skipped

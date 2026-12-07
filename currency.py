"""Offline demonstration exchange rate with an explicit source and date."""
from decimal import Decimal

SOURCE = "https://www.cbr.ru/currency_base/daily/?UniDbQuery.Posted=True&UniDbQuery.To=05.12.2026"
AS_OF = "05.12.2026"
RUB_PER_100_INR = Decimal("89.6124")

def inr_to_rub(rubles_per_hundred_inr, price_inr):
    return Decimal(str(price_inr)) * Decimal(str(rubles_per_hundred_inr)) / 100

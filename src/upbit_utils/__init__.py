# -*- coding: utf-8 -*-
"""업비트 API 유틸리티 모듈"""

from dotenv import load_dotenv, find_dotenv

# .env 파일에서 환경변수 로드
load_dotenv(find_dotenv(usecwd=True))

from upbit_utils.core import (
    coin_list,
    price_ticker,
    price_minute,
    price_minute_range,
    balance,
    order,
    order_list,
    order_cancel,
    loss_cut,
)

__all__ = [
    "coin_list",
    "price_ticker",
    "price_minute",
    "price_minute_range",
    "balance",
    "order",
    "order_list",
    "order_cancel",
    "loss_cut",
]

__version__ = "0.1.1"

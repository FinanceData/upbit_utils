# -*- coding: utf-8 -*-
"""upbit-utils CLI interface"""

import json

import click
import pandas as pd

from upbit_utils import core as upbit


def _print_df(df: pd.DataFrame | None) -> None:
    """DataFrame을 터미널에 출력합니다."""
    if df is None or (isinstance(df, pd.DataFrame) and df.empty):
        click.echo("결과가 없습니다.")
        return
    click.echo(df.to_string())


def _print_json(data) -> None:
    """dict / list를 JSON으로 출력합니다."""
    if data is None:
        click.echo("결과가 없습니다.")
        return
    click.echo(json.dumps(data, indent=2, ensure_ascii=False))


# ── 루트 그룹 ──────────────────────────────────────────────
@click.group()
@click.version_option(version="0.1.0", prog_name="upbit")
def cli():
    """업비트 API CLI 도구"""
    pass


# ── 코인 목록 ──────────────────────────────────────────────
@cli.command()
@click.option("--krw", is_flag=True, help="KRW 마켓만 표시")
@click.option("--btc", is_flag=True, help="BTC 마켓만 표시")
@click.option("--usdt", is_flag=True, help="USDT 마켓만 표시")
def coins(krw, btc, usdt):
    """사용 가능한 마켓(코인) 목록을 조회합니다."""
    df = upbit.coin_list()
    if df is None:
        raise click.ClickException("마켓 목록을 조회하지 못했습니다.")

    if krw:
        df = df[df["market"].str.startswith("KRW-")]
    elif btc:
        df = df[df["market"].str.startswith("BTC-")]
    elif usdt:
        df = df[df["market"].str.startswith("USDT-")]

    _print_df(df)


# ── 현재가 조회 ────────────────────────────────────────────
@cli.command()
@click.argument("markets", default=None, required=False)
def price(markets):
    """현재가를 조회합니다.

    MARKETS: 마켓 코드 (예: KRW-BTC 또는 KRW-BTC,KRW-ETH)
    비워두면 전체 코인의 현재가를 조회합니다.
    """
    df = upbit.price_ticker(markets)
    if df is None:
        raise click.ClickException("현재가를 조회하지 못했습니다.")

    cols = ["market", "trade_price", "signed_change_rate",
            "acc_trade_price_24h", "acc_trade_volume_24h"]
    display_cols = [c for c in cols if c in df.columns]
    _print_df(df[display_cols])


# ── 분봉 캔들 ──────────────────────────────────────────────
@cli.command()
@click.argument("market", default="KRW-BTC")
@click.option("-u", "--unit", default="1",
              type=click.Choice(["1", "3", "5", "10", "15", "30", "60", "240"]),
              help="캔들 단위(분)")
@click.option("-c", "--count", default=200, type=int, help="캔들 개수 (최대 200)")
def candle(market, unit, count):
    """분봉 캔들 데이터를 조회합니다.

    MARKET: 마켓 코드 (기본: KRW-BTC)
    """
    df = upbit.price_minute(market=market, unit=int(unit), count=min(count, 200))
    if df is None:
        raise click.ClickException("캔들 데이터를 조회하지 못했습니다.")
    _print_df(df[["opening_price", "high_price", "low_price", "trade_price",
                   "candle_acc_trade_volume"]])


# ── 기간 캔들 ──────────────────────────────────────────────
@cli.command("candle-range")
@click.argument("market", default="KRW-BTC")
@click.option("-s", "--start", default=None, help="시작 시각 (YYYY-MM-DD [HH:MM:SS])")
@click.option("-e", "--end", default=None, help="종료 시각 (YYYY-MM-DD [HH:MM:SS])")
@click.option("-u", "--unit", default="1",
              type=click.Choice(["1", "3", "5", "10", "15", "30", "60", "240"]),
              help="캔들 단위(분)")
def candle_range(market, start, end, unit):
    """지정 기간의 분봉 캔들 데이터를 조회합니다.

    MARKET: 마켓 코드 (기본: KRW-BTC)
    """
    df = upbit.price_minute_range(market=market, start=start, end=end, unit=int(unit))
    if df is None:
        raise click.ClickException("기간 캔들 데이터를 조회하지 못했습니다.")
    _print_df(df)


# ── 잔고 조회 ──────────────────────────────────────────────
@cli.command()
def balance():
    """계좌 잔고를 조회합니다. (API 키 필요)"""
    df = upbit.balance()
    if df is None:
        raise click.ClickException("API 키를 확인하세요: UPBIT_ACCESS_KEY, UPBIT_SECRET_KEY")
    _print_df(df)


# ── 주문 ───────────────────────────────────────────────────
@cli.command()
@click.argument("market")
@click.argument("volume", type=float)
@click.argument("amount", type=float)
@click.option("--side", default="bid", type=click.Choice(["ask", "bid"]),
              help="ask=매도, bid=매수 (기본: bid)")
@click.option("--ord-type", "ord_type", default="limit",
              type=click.Choice(["limit"]),
              help="주문형태 (기본: limit=지정가)")
@click.confirmation_option(prompt="주문을 실행하시겠습니까?")
def order(market, volume, amount, side, ord_type):
    """주문을 실행합니다. (API 키 필요)

    MARKET: 마켓 코드 (예: KRW-BTC)\n
    VOLUME: 거래량\n
    AMOUNT: 주문 가격
    """
    result = upbit.order(market, volume, amount, side=side, ord_type=ord_type)
    _print_json(result)


# ── 주문 목록 ──────────────────────────────────────────────
@cli.command("orders")
@click.option("-m", "--market", default=None, help="마켓 코드 (비워두면 전체)")
@click.option("-s", "--state", default="wait",
              type=click.Choice(["wait", "watch", "done", "cancel"]),
              help="주문 상태 (기본: wait=대기)")
def orders(market, state):
    """주문 목록을 조회합니다. (API 키 필요)"""
    df = upbit.order_list(market=market, state=state)
    if df is None:
        raise click.ClickException("API 키를 확인하세요.")
    _print_df(df)


# ── 주문 취소 ──────────────────────────────────────────────
@cli.command("cancel")
@click.argument("uid")
@click.confirmation_option(prompt="주문을 취소하시겠습니까?")
def cancel(uid):
    """주문을 취소합니다. (API 키 필요)

    UID: 주문 UUID
    """
    result = upbit.order_cancel(uid)
    _print_json(result)


# ── 손절 ───────────────────────────────────────────────────
@cli.command("losscut")
@click.option("-m", "--markets", default=None,
              help="마켓 코드 (쉼표 구분, 비워두면 전체)")
@click.option("-l", "--loss", default=-0.03, type=float,
              help="손절 비율 (기본: -0.03 = -3%%)")
@click.confirmation_option(prompt="손절 주문을 실행하시겠습니까?")
def losscut(markets, loss):
    """손실 비율 이하의 코인을 전량 매도합니다. (API 키 필요)"""
    upbit.loss_cut(markets=markets, loss=loss)
    click.echo("손절 처리가 완료되었습니다.")


def main():
    cli()


if __name__ == "__main__":
    main()

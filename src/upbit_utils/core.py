# #-*- coding: utf-8 -*-
# upbit_utils.py

import json
import requests
import pandas as pd
import os, uuid, jwt, hashlib
from urllib.parse import urlencode
from datetime import datetime, timedelta
from dotenv import load_dotenv, find_dotenv

# .env 파일에서 환경변수 로드
load_dotenv(find_dotenv(usecwd=True))


def _get_api_keys():
    """
    UPBIT_ACCESS_KEY, UPBIT_SECRET_KEY를 환경변수 또는 .env 파일에서 가져옵니다.
    """
    access_key = os.environ.get('UPBIT_ACCESS_KEY')
    secret_key = os.environ.get('UPBIT_SECRET_KEY')
    if not access_key or not secret_key:
        # 혹시 런타임 중 .env 파일이 생성/변경되었을 경우를 대비해 다시 탐색
        load_dotenv(find_dotenv(usecwd=True))
        access_key = os.environ.get('UPBIT_ACCESS_KEY')
        secret_key = os.environ.get('UPBIT_SECRET_KEY')

    if not access_key or not secret_key:
        print('Invalid access key or secret key. Set UPBIT_ACCESS_KEY and UPBIT_SECRET_KEY in .env or environment variable.')
        return None, None
    return access_key, secret_key

def coin_list():
    '''
    사용가능한 마켓 코드 목록을 조회합니다
    '''
    url = "https://api.upbit.com/v1/market/all"
    querystring = {"isDetails":"false"}
    response = requests.request("GET", url, params=querystring)
    j = json.loads(response.text)
    if type(j) == dict:
        print(j) # print error message
        return None
    return pd.json_normalize(j)


def price_ticker(markets=None):
    """
    요청 당시 종목의 현재가 정보를 반환합니다
    :param markets: 마켓 코드 (None 이면 모든 ticker의 가격을 반환합니다)
    :return: 종목별 현재가 정보(DataFrame)
    """
    markets = ','.join(coin_list()['market'].values) if not markets else markets
    url = f"https://api.upbit.com/v1/ticker?markets={markets}"
    headers = {"Accept": "application/json"}
    response = requests.request("GET", url, headers=headers)
    j = json.loads(response.text)
    if type(j) == dict:
        print(f'"{markets}" {j}')
        return None
    return pd.json_normalize(j)


def price_minute(market="KRW-BTC", unit=1, to=None, count=200, tz='KST'):
    '''
    내부적으로 사용하는 함수 (API 호출)
    * market: 마켓 코드 (ex. KRW-BTC)
    * unit: 분 단위. 가능한 값 : 1, 3, 5, 15, 10, 30, 60, 240
    * to: 마지막 캔들 시각 (비우면 가장 최근)
    * count: 캔들개수 최대 200개
    * tz: 기준시간(기본값은 KST)
    '''
    to = pd.to_datetime(to) if to else datetime.now()
    to = to - timedelta(hours=9) if tz.upper() == 'KST' else pd.to_datetime(to)
    url = f"https://api.upbit.com/v1/candles/minutes/{unit}"
    qs = {"market":market, "to": pd.to_datetime(to).strftime('%Y-%m-%d %H:%M:%S'), "count": count} 
    df = None
    try:
        r = requests.get(url, params=qs)
        j = json.loads(r.text)
        df = pd.json_normalize(j)
    except Exception as e:
        print(e, f'status_code: {r.status_code}')
        return None

    df['candle_date_time_utc'] = pd.to_datetime(df['candle_date_time_utc'])
    df['candle_date_time_kst'] = pd.to_datetime(df['candle_date_time_kst'])
    df = df.set_index('candle_date_time_kst') if tz.upper() == 'KST' else df.set_index('candle_date_time_utc') 
    df.index.name = 'Date'
    df = df.sort_index()
    return df

def price_minute_range(market, start=None, end=None, unit=1):
    '''
    분단위 가격 데이터를 가져옵니다
    :param market: 마켓 코드 (ex. "KRW-BTC")
    :param start: 시작 캔들 시각 (ie, "YYYY-MM-DD HH:MM:SS")
    :param end: 마지막 캔들 시각 (ie, "YYYY-MM-DD HH:MM:SS")
    :param unit: 캔들 단위(분) 가능한 값 : 1, 3, 5, 10, 15, 30, 60, 240
    :return: 분단위 캔들데이터(DataFrame)
    '''
    col_map = { 'opening_price':'Open', 'high_price':'High', 'low_price':'Low', 'trade_price':'Close', 
                    'candle_acc_trade_volume':'Volume', 'candle_acc_trade_price':'Amount' }
    m = unit * 200 
    end = pd.to_datetime(end) if end else datetime.now()
    start = pd.to_datetime(start) if start else end - timedelta(hours=24)
    dt_list = pd.date_range(start, end+timedelta(minutes=m), freq=f'{m} min')
    df = pd.concat([price_minute(market=f"{market}", unit=unit, to=dt, count=200) for dt in dt_list[1:]])
    df.index.name = 'Date'
    df = df.rename(columns=col_map)
    df = df[~df.index.duplicated(keep='first')]
    return df.loc[start:end][['Open', 'High', 'Low', 'Close', 'Volume', 'Amount']]


def balance():
    '''
    잔고를 조회합니다
    :return:
    '''
    access_key, secret_key = _get_api_keys()
    if not access_key or not secret_key:
        return None

    payload = {
        'access_key': access_key,
        'nonce': str(uuid.uuid4()),
    }

    jwt_token = jwt.encode(payload, secret_key)
    authorize_token = 'Bearer {}'.format(jwt_token)
    headers = {"Authorization": authorize_token}

    server_url = 'https://api.upbit.com'
    res = requests.get(server_url + "/v1/accounts", headers=headers)
    assets = pd.json_normalize(res.json())
    assets['balance'] = pd.to_numeric(assets['balance'])
    assets['locked'] = pd.to_numeric(assets['locked'])
    assets['avg_buy_price'] = pd.to_numeric(assets['avg_buy_price'])
    assets['market'] = assets['unit_currency'] + '-' + assets['currency']

    price = price_ticker()
    balance = pd.merge(assets[['market', 'balance', 'avg_buy_price', 'avg_buy_price_modified']], price[['market', 'trade_price']], how='left')
    balance['ratio'] = balance['trade_price'] / balance['avg_buy_price'] - 1
    return balance


def order(market, volume, price, side='ask', ord_type='limit'):
    '''
    주문을 실행합니다
    :param market: 코인, 예: 'KRW-BTC'
    :param volume: 거래량
    :param price: 가격
    :param side: 매매 'ask'=매도, 'bid'=매수
    :param ord_type: 주문형태 'limit'=지정가
    :return:
    '''
    access_key, secret_key = _get_api_keys()
    if not access_key or not secret_key:
        return None
    
    query = {
        'market': market, # 예: 'KRW-BTC'
        'side': side, # ask=매도, bid=매수  
        'volume': volume,
        'price': price, # trade_price(현재가)
        'ord_type': ord_type, # limit=지정가
    }
    query_string = urlencode(query).encode()

    m = hashlib.sha512()
    m.update(query_string)
    query_hash = m.hexdigest()

    payload = {
        'access_key': access_key,
        'nonce': str(uuid.uuid4()),
        'query_hash': query_hash,
        'query_hash_alg': 'SHA512',
    }

    jwt_token = jwt.encode(payload, secret_key)
    authorize_token = 'Bearer {}'.format(jwt_token)
    headers = {"Authorization": authorize_token}
    server_url = 'https://api.upbit.com'
    res = requests.post(server_url + "/v1/orders", params=query, headers=headers)
    return res.json()


def order_list(market=None, state='wait'):
    '''
    주문 리스트 조회합니다
    :param market: 코인 예: 'KRW-BTC' (비워두면, 모든 코인을 조회합니다) 
    :param state: 'wait'=대기(default), 'watch'=예약주문대기, 'done'=전체체결완료, 'cancel'=주문 취소
    :return:
    '''
    access_key, secret_key = _get_api_keys()
    if not access_key or not secret_key:
        return None

    query = {
        'market': market, # 마켓
        'state': state, # 'wait'=대기(default), 'watch'=예약주문대기, 'done'=전체체결완료, 'cancel'=주문 취소
    }
    if not market:
        query.pop('market', None)
    query_string = urlencode(query).encode()

    m = hashlib.sha512()
    m.update(query_string)
    query_hash = m.hexdigest()

    payload = {
        'access_key': access_key,
        'nonce': str(uuid.uuid4()),
        'query_hash': query_hash,
        'query_hash_alg': 'SHA512',
    }

    jwt_token = jwt.encode(payload, secret_key)
    authorize_token = 'Bearer {}'.format(jwt_token)
    headers = {"Authorization": authorize_token}
    server_url = 'https://api.upbit.com'
    res = requests.get(server_url + "/v1/orders", params=query, headers=headers)
    return pd.json_normalize(res.json())


def order_cancel(uid):
    '''
    주문을 취소합니다.
    :param uuid: 비워두면, 모든 미체결 주문을 취소합니다
    :return: 처리 결과
    :rtype: dict
    '''
    access_key, secret_key = _get_api_keys()
    if not access_key or not secret_key:
        return None

    query = {'uuid': uid,}
    query_string = urlencode(query).encode()

    m = hashlib.sha512()
    m.update(query_string)
    query_hash = m.hexdigest()

    payload = {
        'access_key': access_key,
        'nonce': str(uuid.uuid4()),
        'query_hash': query_hash,
        'query_hash_alg': 'SHA512',
    }

    jwt_token = jwt.encode(payload, secret_key)
    authorize_token = 'Bearer {}'.format(jwt_token)
    headers = {"Authorization": authorize_token}
    server_url = 'https://api.upbit.com'
    res = requests.delete(server_url + "/v1/order", params=query, headers=headers)
    return res.json()


def loss_cut(markets=None, loss=-0.03):
    '''
    손절처리합니다 (전량 매도 주문을 수행합니다)
    :param market: 코인 예: 'KRW-BTC' (비워두면, 모든 코인을 손절처리합니다) 
    :param loss: 손실비율
    '''
    bal = balance()
    if markets:
        bal = bal[bal["market"].str.contains(markets.replace(',','|'))] if type(markets) is str else bal
        bal = bal[bal["market"].str.contains('|'.join(markets))] if type(markets) is list else bal
    if not len(bal):
        return None
    for ix, row in bal.iterrows():
        market, volume, price, ratio = row['market'], row['balance'], row['trade_price'], row['ratio']
        _ = order(market, volume, price) if ratio <= loss else None
        
        

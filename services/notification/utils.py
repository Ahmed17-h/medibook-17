"""Shared helpers: one error format, DB connection, safe calls to other services."""
import datetime
from decimal import Decimal

import mysql.connector
import requests
from flask import jsonify

import config


class ApiError(Exception):
    """Raise this anywhere; the handler in app.py turns it into the standard JSON error."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def error_response(status, code, message):
    return jsonify({"error": {"code": code, "message": message}}), status


def get_db():
    return mysql.connector.connect(**config.DB_CONFIG)


def money(value):
    """Decimal/float -> number rounded to 2 decimals."""
    return float(Decimal(str(value)).quantize(Decimal("0.01")))


def fmt_time(t):
    """MySQL TIME (timedelta) -> 'HH:MM'."""
    return (datetime.datetime.min + t).strftime("%H:%M")


def fmt_date(d):
    """datetime.date -> 'YYYY-MM-DD'."""
    return d.isoformat()


def call_service(method, url, **kwargs):
    """Call another service. Returns (status_code, json_body).
    Down / timeout -> ApiError 503 SERVICE_UNAVAILABLE. Callers decide what to do with 4xx."""
    try:
        resp = requests.request(method, url, timeout=config.REQUEST_TIMEOUT, **kwargs)
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
        raise ApiError(503, "SERVICE_UNAVAILABLE", f"Service at {url} is unavailable")
    try:
        body = resp.json()
    except ValueError:
        raise ApiError(503, "SERVICE_UNAVAILABLE", f"Bad reply from {url}")
    return resp.status_code, body

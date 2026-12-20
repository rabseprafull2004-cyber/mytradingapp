import calendar
import datetime
import random
from fyers_apiv3 import fyersModel


class BrokerConnector:

    def __init__(self, mode="PAPER", client_id="", access_token=""):
        self.mode = mode
        self.client_id = client_id
        self.access_token = access_token
        self.fyers = None

        if self.client_id and self.access_token:
            self.fyers = fyersModel.FyersModel(
                client_id=self.client_id,
                is_async=False,
                token=self.access_token,
                log_path="",
            )

    # -----------------------------
    # CONNECTION
    # -----------------------------

    def is_connected(self):
        return self.fyers is not None

    def set_mode(self, mode):
        if mode not in ("PAPER", "REAL"):
            raise ValueError("Invalid trading mode")
        self.mode = mode

    def _check_connection(self):
        if not self.fyers:
            raise RuntimeError("FYERS API is not connected")

    # -----------------------------
    # EXPIRY
    # -----------------------------

    def _get_expiry_date(self, index):
        today = datetime.date.today()

        if index == "NIFTY":
            target_weekday = 1
        elif index == "SENSEX":
            target_weekday = 3
        else:
            raise ValueError("Invalid index")

        days_ahead = (target_weekday - today.weekday()) % 7
        return today + datetime.timedelta(days=days_ahead)

    def get_current_expiry(self, index):
        return self._get_expiry_date(index).strftime("%d %b %Y")

    def get_fyers_option_symbol(self, index, strike, opt_type):

        if index not in ("NIFTY", "SENSEX"):
            raise ValueError("Invalid index")

        if opt_type not in ("CE", "PE"):
            raise ValueError("Invalid option type")

        exp = self._get_expiry_date(index)

        target_weekday = 1 if index == "NIFTY" else 3

        yy = exp.strftime("%y")
        exch = "NSE" if index == "NIFTY" else "BSE"

        last_day = calendar.monthrange(exp.year, exp.month)[1]
        last_date = datetime.date(exp.year, exp.month, last_day)

        last_target_day = last_date - datetime.timedelta(
            days=(last_date.weekday() - target_weekday) % 7
        )

        if exp == last_target_day:
            return (
                f"{exch}:{index}{yy}"
                f"{exp.strftime('%b').upper()}"
                f"{int(strike)}{opt_type}"
            )

        month_codes = {
            1: "1", 2: "2", 3: "3",
            4: "4", 5: "5", 6: "6",
            7: "7", 8: "8", 9: "9",
            10: "O", 11: "N", 12: "D",
        }

        return (
            f"{exch}:{index}{yy}"
            f"{month_codes[exp.month]}"
            f"{exp.strftime('%d')}"
            f"{int(strike)}{opt_type}"
        )

    # -----------------------------
    # LIVE SPOT PRICE
    # -----------------------------

    def get_next_spot_prices(self, current_spots):

        self._check_connection()

        response = self.fyers.quotes(
            data={
                "symbols": "NSE:NIFTY50-INDEX,BSE:SENSEX-INDEX"
            }
        )

        if response.get("s") != "ok":
            raise RuntimeError(
                f"FYERS Spot Error: {response}"
            )

        updated = dict(current_spots)

        for item in response.get("d", []):

            name = item.get("n", "")
            value = item.get("v", {}).get("lp")

            if value is None or float(value) <= 0:
                continue

            if "NIFTY50" in name:
                updated["NIFTY"] = round(float(value), 2)

            elif "SENSEX" in name:
                updated["SENSEX"] = round(float(value), 2)

        if not updated.get("NIFTY") or not updated.get("SENSEX"):
            raise RuntimeError("Live Spot Price unavailable")

        return updated

    # -----------------------------
    # LIVE OPTION PRICES
    # -----------------------------

    def get_bulk_option_ltps(self, index, spot, strike_pairs):

        self._check_connection()

        if not strike_pairs:
            return {}

        symbols = list(dict.fromkeys([
            self.get_fyers_option_symbol(index, strike, opt_type)
            for strike, opt_type in strike_pairs
        ]))

        response = self.fyers.quotes(
            data={
                "symbols": ",".join(symbols)
            }
        )

        if response.get("s") != "ok":
            raise RuntimeError(
                f"FYERS Option Quote Error: {response}"
            )

        raw_prices = {}

        for item in response.get("d", []):

            symbol = item.get("n")
            ltp = item.get("v", {}).get("lp")

            if symbol and ltp is not None and float(ltp) > 0:
                raw_prices[symbol] = round(float(ltp), 2)

        ltp_map = {}

        for strike, opt_type in strike_pairs:

            symbol = self.get_fyers_option_symbol(
                index, strike, opt_type
            )

            if symbol in raw_prices:
                ltp_map[(strike, opt_type)] = raw_prices[symbol]

        return ltp_map

    # -----------------------------
    # LIVE CANDLE DATA
    # -----------------------------

    def get_live_candles(self, index, timeframe="1", limit=100):

        self._check_connection()

        index_symbols = {
            "NIFTY": "NSE:NIFTY50-INDEX",
            "SENSEX": "BSE:SENSEX-INDEX",
        }

        if index not in index_symbols:
            raise ValueError("Invalid index")

        allowed = ["1", "2", "3", "5", "10", "15", "30", "60", "D"]

        if timeframe not in allowed:
            raise ValueError("Unsupported timeframe")

        end = datetime.date.today()
        start = end - datetime.timedelta(days=10)

        response = self.fyers.history(
            data={
                "symbol": index_symbols[index],
                "resolution": timeframe,
                "date_format": "1",
                "range_from": start.strftime("%Y-%m-%d"),
                "range_to": end.strftime("%Y-%m-%d"),
                "cont_flag": "1",
            }
        )

        if response.get("s") != "ok":
            raise RuntimeError(
                f"FYERS Candle Error: {response}"
            )

        candles = response.get("candles", [])

        if not candles:
            raise RuntimeError("Live Candles unavailable")

        result = []

        for candle in candles[-limit:]:

            result.append({
                "time": int(candle[0]),
                "open": float(candle[1]),
                "high": float(candle[2]),
                "low": float(candle[3]),
                "close": float(candle[4]),
                "volume": float(candle[5]),
            })

        return result

    # -----------------------------
    # MARKET BUY
    # -----------------------------

    def place_market_order(
        self,
        index,
        expiry,
        strike,
        opt_type,
        lots,
        lot_qty,
        price,
    ):

        if lots < 1 or lot_qty < 1:
            return {
                "status": "FAILED",
                "message": "Invalid quantity",
            }

        if price is None or float(price) <= 0:
            return {
                "status": "FAILED",
                "message": "Valid live option price required",
            }

        total_qty = int(lots * lot_qty)

        try:
            symbol = self.get_fyers_option_symbol(
                index, strike, opt_type
            )

            now = datetime.datetime.now().strftime("%H:%M:%S")

            # PAPER MODE
            if self.mode == "PAPER":

                return {
                    "status": "SUCCESS",
                    "order_id": f"PPR-{random.randint(10000, 99999)}",
                    "symbol": f"{index} {strike} {opt_type}",
                    "fyers_sym": symbol,
                    "strike": strike,
                    "opt_type": opt_type,
                    "qty": total_qty,
                    "entry_price": float(price),
                    "time": now,
                }

            # REAL MODE
            self._check_connection()

            order_data = {
                "symbol": symbol,
                "qty": total_qty,
                "type": 2,
                "side": 1,
                "productType": "INTRADAY",
                "limitPrice": 0,
                "stopPrice": 0,
                "validity": "DAY",
                "disclosedQty": 0,
                "offlineOrder": False,
            }

            response = self.fyers.place_order(
                data=order_data
            )

            if response.get("s") != "ok":
                return {
                    "status": "FAILED",
                    "message": response.get(
                        "message", str(response)
                    ),
                }

            return {
                "status": "SUCCESS",
                "order_id": response.get("id"),
                "symbol": f"{index} {strike} {opt_type}",
                "fyers_sym": symbol,
                "strike": strike,
                "opt_type": opt_type,
                "qty": total_qty,
                "entry_price": float(price),
                "time": now,
            }

        except Exception as error:

            return {
                "status": "FAILED",
                "message": str(error),
            }

    # -----------------------------
    # MARKET EXIT
    # -----------------------------

    def exit_market_order(
        self,
        order_id,
        symbol,
        qty,
        exit_price,
        fyers_sym="",
    ):

        try:

            if qty <= 0 or exit_price is None or float(exit_price) <= 0:
                return {
                    "status": "FAILED",
                    "message": "Invalid exit quantity or price",
                }

            if self.mode == "PAPER":
                return {
                    "status": "CLOSED",
                    "exit_price": float(exit_price),
                }

            self._check_connection()

            if not fyers_sym:
                return {
                    "status": "FAILED",
                    "message": "FYERS trading symbol missing",
                }

            exit_data = {
                "symbol": fyers_sym,
                "qty": int(qty),
                "type": 2,
                "side": -1,
                "productType": "INTRADAY",
                "limitPrice": 0,
                "stopPrice": 0,
                "validity": "DAY",
                "disclosedQty": 0,
                "offlineOrder": False,
            }

            response = self.fyers.place_order(
                data=exit_data
            )

            if response.get("s") != "ok":
                return {
                    "status": "FAILED",
                    "message": response.get(
                        "message", str(response)
                    ),
                }

            return {
                "status": "CLOSED",
                "exit_price": float(exit_price),
                "exit_order_id": response.get("id"),
            }

        except Exception as error:

            return {
                "status": "FAILED",
                "message": str(error),
            }

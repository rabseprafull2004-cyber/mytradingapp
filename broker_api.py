import datetime
import random
from fyers_apiv3 import fyersModel

class BrokerConnector:
    def __init__(self, mode="PAPER", client_id="", access_token=""):
        self.mode = mode
        self.client_id = client_id
        self.access_token = access_token
        self.fyers = None
        # Fyers लॉगिन असेल तर PAPER आणि REAL दोन्हीसाठी लाइव्ह डेटा चालू राहील
        if self.client_id and self.access_token:
            self.fyers = fyersModel.FyersModel(client_id=self.client_id, is_async=False, token=self.access_token, log_path="")

    def get_current_expiry(self, index):
        today = datetime.date.today()
        target_weekday = 1 if index == "NIFTY" else 3
        days_ahead = target_weekday - today.weekday()
        if days_ahead < 0:
            days_ahead += 7
        expiry_date = today + datetime.timedelta(days=days_ahead)
        return expiry_date.strftime("%d %b %Y")

    def get_fyers_option_symbol(self, index, strike, opt_type):
        today = datetime.date.today()
        target_weekday = 1 if index == "NIFTY" else 3
        days_ahead = target_weekday - today.weekday()
        if days_ahead < 0:
            days_ahead += 7
        exp = today + datetime.timedelta(days=days_ahead)
        yy = exp.strftime("%y")
        month_codes = {1:"1", 2:"2", 3:"3", 4:"4", 5:"5", 6:"6", 7:"7", 8:"8", 9:"9", 10:"O", 11:"N", 12:"D"}
        m_code = month_codes[exp.month]
        dd = exp.strftime("%d")
        exch = "NSE" if index == "NIFTY" else "BSE"
        return f"{exch}:{index}{yy}{m_code}{dd}{int(strike)}{opt_type}"

    def get_next_spot_prices(self, current_spots):
        if self.fyers:
            try:
                res = self.fyers.quotes(data={"symbols": "NSE:NIFTY50-INDEX,BSE:SENSEX-INDEX"})
                if res.get("s") == "ok":
                    for item in res["d"]:
                        if "NIFTY50" in item["n"]:
                            current_spots["NIFTY"] = round(float(item["v"]["lp"]), 2)
                        elif "SENSEX" in item["n"]:
                            current_spots["SENSEX"] = round(float(item["v"]["lp"]), 2)
                return current_spots
            except Exception:
                return current_spots
        return {
            "NIFTY": round(current_spots["NIFTY"] + random.uniform(-12, 12), 2),
            "SENSEX": round(current_spots["SENSEX"] + random.uniform(-35, 35), 2)
        }

    def get_option_ltp(self, index, spot, strike, opt_type):
        if self.fyers:
            try:
                sym = self.get_fyers_option_symbol(index, strike, opt_type)
                res = self.fyers.quotes(data={"symbols": sym})
                if res.get("s") == "ok" and res["d"]:
                    return round(float(res["d"][0]["v"]["lp"]), 2)
            except Exception:
                pass
        diff = (spot - strike) if opt_type == "CE" else (strike - spot)
        intrinsic = max(0, diff)
        time_val = max(8.0, (130 if index == "NIFTY" else 340) - abs(spot - strike) * 0.35)
        return round(intrinsic + time_val + random.uniform(-1.5, 1.5), 2)

    def place_market_order(self, index, expiry, strike, opt_type, lots, lot_qty, price):
        total_qty = lots * lot_qty
        sym = self.get_fyers_option_symbol(index, strike, opt_type)
        if self.mode == "REAL" and self.fyers:
            order_data = {
                "symbol": sym, "qty": total_qty, "type": 2, "side": 1,
                "productType": "INTRADAY", "limitPrice": 0, "stopPrice": 0,
                "validity": "DAY", "disclosedQty": 0, "offlineOrder": False
            }
            res = self.fyers.place_order(data=order_data)
            oid = res.get("id", f"FY-{random.randint(1000,9999)}")
            return {"status": "SUCCESS", "order_id": oid, "symbol": f"{index} {strike} {opt_type}", "fyers_sym": sym, "strike": strike, "opt_type": opt_type, "qty": total_qty, "entry_price": price, "time": datetime.datetime.now().strftime("%H:%M:%S")}
        return {"status": "SUCCESS", "order_id": f"PPR-{random.randint(10000, 99999)}", "symbol": f"{index} {strike} {opt_type}", "fyers_sym": sym, "strike": strike, "opt_type": opt_type, "qty": total_qty, "entry_price": price, "time": datetime.datetime.now().strftime("%H:%M:%S")}

    def exit_market_order(self, order_id, symbol, qty, exit_price, fyers_sym=""):
        if self.mode == "REAL" and self.fyers and fyers_sym:
            exit_data = {
                "symbol": fyers_sym, "qty": qty, "type": 2, "side": -1,
                "productType": "INTRADAY", "limitPrice": 0, "stopPrice": 0,
                "validity": "DAY", "disclosedQty": 0, "offlineOrder": False
            }
            self.fyers.place_order(data=exit_data)
        return {"status": "CLOSED", "exit_price": exit_price}
